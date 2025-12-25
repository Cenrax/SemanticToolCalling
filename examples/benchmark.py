import asyncio
import os
import time
import json
from datetime import datetime
from typing import Any
from dotenv import load_dotenv
import httpx
import sys
sys.path.insert(0, "/Users/subham/Desktop/codes/toolsemantic")
from openai import OpenAI
from src.core.models import Tool
from src.agent.tool_executor import ToolExecutor


class BenchmarkAgent:
    def __init__(
        self,
        openai_api_key: str,
        tool_registry_url: str = "http://localhost:8000",
        model: str = "gpt-4.1-mini"
    ):
        self.client = OpenAI(api_key=openai_api_key)
        self.tool_registry_url = tool_registry_url
        self.model = model
        self.executor = ToolExecutor()
        
        self.pricing = {
            "gpt-5.1": {
                "input": 1.25 / 1_000_000,
                "output": 10.00 / 1_000_000
            },
            "gpt-5.2": {
                "input": 1.75 / 1_000_000,
                "output": 14.00 / 1_000_000
            },
            "gpt-4.1": {
                "input": 2.00 / 1_000_000,
                "output": 8.00 / 1_000_000
            },
            "gpt-4.1-mini": {
                "input": 0.40 / 1_000_000,
                "output": 1.60 / 1_000_000
            }
        }
    
    def _convert_tool_to_openai_format(self, tool: Tool) -> dict:
        from src.core.models import ParameterType
        
        properties = {}
        required = []
        
        for param in tool.parameters:
            param_schema = {
                "type": self._map_parameter_type(param.type),
                "description": param.description
            }
            
            if param.enum:
                param_schema["enum"] = param.enum
            
            if param.type == ParameterType.ARRAY:
                param_schema["items"] = {"type": "string"}
            
            properties[param.name] = param_schema
            
            if param.required:
                required.append(param.name)
        
        return {
            "type": "function",
            "function": {
                "name": tool.id,
                "description": tool.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required
                }
            }
        }
    
    def _map_parameter_type(self, param_type) -> str:
        from src.core.models import ParameterType
        
        mapping = {
            ParameterType.STRING: "string",
            ParameterType.INTEGER: "integer",
            ParameterType.FLOAT: "number",
            ParameterType.BOOLEAN: "boolean",
            ParameterType.ARRAY: "array",
            ParameterType.OBJECT: "object",
            ParameterType.ANY: "string"
        }
        return mapping.get(param_type, "string")
    
    async def get_relevant_tools(self, query: str, max_tools: int = 10) -> list[Tool]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.tool_registry_url}/api/v1/tools/select",
                params={
                    "query": query,
                    "max_tools": max_tools,
                    "min_confidence": 0.4
                }
            )
            response.raise_for_status()
            data = response.json()
            return [Tool(**tool) for tool in data["tools"]]
    
    async def get_all_tools(self) -> list[Tool]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.tool_registry_url}/api/v1/tools",
                params={"limit": 100}
            )
            response.raise_for_status()
            data = response.json()
            return [Tool(**tool) for tool in data]
    
    async def run_conversation(
        self,
        query: str,
        tools: list[Tool],
        use_semantic: bool
    ) -> dict[str, Any]:
        start_time = time.time()
        
        openai_tools = [
            self._convert_tool_to_openai_format(tool)
            for tool in tools
        ]
        
        system_prompt = """You are a helpful AI assistant. Use the available tools to accomplish user tasks efficiently."""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query}
        ]
        
        tool_calls_made = []
        iterations = 0
        total_input_tokens = 0
        total_output_tokens = 0
        
        while iterations < 5:
            iterations += 1
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=openai_tools if openai_tools else None,
                tool_choice="auto" if openai_tools else None
            )
            
            total_input_tokens += response.usage.prompt_tokens
            total_output_tokens += response.usage.completion_tokens
            
            assistant_message = response.choices[0].message
            
            if assistant_message.tool_calls:
                messages.append({
                    "role": "assistant",
                    "content": assistant_message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": tc.type,
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        }
                        for tc in assistant_message.tool_calls
                    ]
                })
                
                for tool_call in assistant_message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)
                    
                    result = await self.executor.execute_tool(function_name, function_args)
                    
                    tool_calls_made.append({
                        "tool": function_name,
                        "arguments": function_args,
                        "result": result
                    })
                    
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result)
                    })
            else:
                break
        
        end_time = time.time()
        latency = end_time - start_time
        
        total_tokens = total_input_tokens + total_output_tokens
        cost = (
            total_input_tokens * self.pricing[self.model]["input"] +
            total_output_tokens * self.pricing[self.model]["output"]
        )
        
        return {
            "latency": latency,
            "input_tokens": total_input_tokens,
            "output_tokens": total_output_tokens,
            "total_tokens": total_tokens,
            "cost": cost,
            "tools_sent": len(tools),
            "tool_calls": len(tool_calls_made),
            "iterations": iterations,
            "use_semantic": use_semantic
        }


async def run_benchmark():
    print("\n" + "="*80)
    print("BENCHMARK: Semantic Tool Selection vs All Tools")
    print("="*80)
    
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("\nError: OPENAI_API_KEY not found in .env file")
        return
    
    agent = BenchmarkAgent(
        openai_api_key=api_key,
        tool_registry_url="http://localhost:8000",
        model="gpt-4.1-mini"
    )
    
    test_queries = [
        "Deploy my api-service application version 2.0 to production environment",
        "Send a slack message to #engineering channel about deployment complete",
        "Clone repository from github, run tests, and build docker image",
        "Create a backup of the production database with compression enabled",
        "Create an issue for login bug, assign to user-123, and send email notification"
    ]
    
    print(f"\nRunning {len(test_queries)} test queries in both modes...\n")
    
    all_tools = await agent.get_all_tools()
    print(f"Loaded {len(all_tools)} total tools from registry\n")
    
    results_with_semantic = []
    results_without_semantic = []
    
    for i, query in enumerate(test_queries, 1):
        print("─" * 80)
        print(f"\nRound {i}/{len(test_queries)}")
        print(f"Query: {query}\n")
        
        print("   WITH Semantic Search...")
        relevant_tools = await agent.get_relevant_tools(query, max_tools=10)
        result_with = await agent.run_conversation(query, relevant_tools, use_semantic=True)
        results_with_semantic.append(result_with)
        
        print(f"      Latency: {result_with['latency']:.2f}s")
        print(f"      Tokens: {result_with['total_tokens']} (in: {result_with['input_tokens']}, out: {result_with['output_tokens']})")
        print(f"      Cost: ${result_with['cost']:.6f}")
        print(f"      Tools: {result_with['tools_sent']} sent, {result_with['tool_calls']} called\n")
        
        print("   WITHOUT Semantic Search (All Tools)...")
        result_without = await agent.run_conversation(query, all_tools, use_semantic=False)
        results_without_semantic.append(result_without)
        
        print(f"      Latency: {result_without['latency']:.2f}s")
        print(f"      Tokens: {result_without['total_tokens']} (in: {result_without['input_tokens']}, out: {result_without['output_tokens']})")
        print(f"      Cost: ${result_without['cost']:.6f}")
        print(f"      Tools: {result_without['tools_sent']} sent, {result_without['tool_calls']} called\n")
        
        token_savings = ((result_without['total_tokens'] - result_with['total_tokens']) / result_without['total_tokens']) * 100
        cost_savings = ((result_without['cost'] - result_with['cost']) / result_without['cost']) * 100
        
        print(f"   Savings: {token_savings:.1f}% tokens | {cost_savings:.1f}% cost\n")
        
        await asyncio.sleep(1)
    
    print("\n" + "="*80)
    print("FINAL COMPARISON")
    print("="*80)
    
    total_with = {
        "latency": sum(r["latency"] for r in results_with_semantic),
        "tokens": sum(r["total_tokens"] for r in results_with_semantic),
        "input_tokens": sum(r["input_tokens"] for r in results_with_semantic),
        "output_tokens": sum(r["output_tokens"] for r in results_with_semantic),
        "cost": sum(r["cost"] for r in results_with_semantic),
        "avg_tools": sum(r["tools_sent"] for r in results_with_semantic) / len(results_with_semantic)
    }
    
    total_without = {
        "latency": sum(r["latency"] for r in results_without_semantic),
        "tokens": sum(r["total_tokens"] for r in results_without_semantic),
        "input_tokens": sum(r["input_tokens"] for r in results_without_semantic),
        "output_tokens": sum(r["output_tokens"] for r in results_without_semantic),
        "cost": sum(r["cost"] for r in results_without_semantic),
        "avg_tools": sum(r["tools_sent"] for r in results_without_semantic) / len(results_without_semantic)
    }
    
    token_reduction = ((total_without["tokens"] - total_with["tokens"]) / total_without["tokens"]) * 100
    cost_reduction = ((total_without["cost"] - total_with["cost"]) / total_without["cost"]) * 100
    latency_improvement = ((total_without["latency"] - total_with["latency"]) / total_without["latency"]) * 100
    
    print(f"\n┌─────────────────────────────────────────────────────────────────────┐")
    print(f"│ WITH SEMANTIC SEARCH                                                │")
    print(f"├─────────────────────────────────────────────────────────────────────┤")
    print(f"│ Total Latency:     {total_with['latency']:>8.2f}s                                     │")
    print(f"│ Avg Latency:       {total_with['latency']/len(results_with_semantic):>8.2f}s per query                           │")
    print(f"│ Total Tokens:      {total_with['tokens']:>8,} (in: {total_with['input_tokens']:>6,}, out: {total_with['output_tokens']:>6,})      │")
    print(f"│ Total Cost:        ${total_with['cost']:>7.6f}                                    │")
    print(f"│ Avg Tools Sent:    {total_with['avg_tools']:>8.1f}                                       │")
    print(f"└─────────────────────────────────────────────────────────────────────┘")
    
    print(f"\n┌─────────────────────────────────────────────────────────────────────┐")
    print(f"│ WITHOUT SEMANTIC SEARCH (All Tools)                                 │")
    print(f"├─────────────────────────────────────────────────────────────────────┤")
    print(f"│ Total Latency:     {total_without['latency']:>8.2f}s                                     │")
    print(f"│ Avg Latency:       {total_without['latency']/len(results_without_semantic):>8.2f}s per query                           │")
    print(f"│ Total Tokens:      {total_without['tokens']:>8,} (in: {total_without['input_tokens']:>6,}, out: {total_without['output_tokens']:>6,})      │")
    print(f"│ Total Cost:        ${total_without['cost']:>7.6f}                                    │")
    print(f"│ Avg Tools Sent:    {total_without['avg_tools']:>8.1f}                                       │")
    print(f"└─────────────────────────────────────────────────────────────────────┘")
    
    print(f"\n┌─────────────────────────────────────────────────────────────────────┐")
    print(f"│ IMPROVEMENTS WITH SEMANTIC SEARCH                                │")
    print(f"├─────────────────────────────────────────────────────────────────────┤")
    print(f"│ Token Reduction:   {token_reduction:>7.1f}%                                        │")
    print(f"│ Cost Reduction:    {cost_reduction:>7.1f}%                                        │")
    print(f"│ Latency Improvement: {latency_improvement:>5.1f}%                                        │")
    print(f"│ Tools Reduction:   {((total_without['avg_tools'] - total_with['avg_tools']) / total_without['avg_tools'] * 100):>7.1f}%                                        │")
    print(f"└─────────────────────────────────────────────────────────────────────┘")
    
    results_data = {
        "timestamp": datetime.utcnow().isoformat(),
        "model": agent.model,
        "test_queries": test_queries,
        "with_semantic": {
            "results": results_with_semantic,
            "totals": total_with
        },
        "without_semantic": {
            "results": results_without_semantic,
            "totals": total_without
        },
        "improvements": {
            "token_reduction_percent": token_reduction,
            "cost_reduction_percent": cost_reduction,
            "latency_improvement_percent": latency_improvement
        }
    }
    
    output_file = f"results/benchmark_results_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(results_data, f, indent=2)
    
    print(f"\nResults saved to: {output_file}\n")


if __name__ == "__main__":
    asyncio.run(run_benchmark())
