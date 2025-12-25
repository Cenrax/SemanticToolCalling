import json
from typing import Any
import httpx
from openai import OpenAI
from src.core.models import Tool, Parameter, ParameterType
from src.agent.tool_executor import ToolExecutor


class OpenAIToolAgent:
    def __init__(
        self,
        openai_api_key: str,
        tool_registry_url: str = "http://localhost:8000",
        model: str = "gpt-5.1",
        max_tools: int = 10,
        min_confidence: float = 0.7
    ):
        self.client = OpenAI(api_key=openai_api_key)
        self.tool_registry_url = tool_registry_url
        self.model = model
        self.max_tools = max_tools
        self.min_confidence = min_confidence
        self.executor = ToolExecutor()
        self.conversation_history: list[dict] = []
    
    def _convert_tool_to_openai_format(self, tool: Tool) -> dict:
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
    
    def _map_parameter_type(self, param_type: ParameterType) -> str:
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
    
    async def get_relevant_tools(self, query: str) -> list[Tool]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.tool_registry_url}/api/v1/tools/select",
                params={
                    "query": query,
                    "max_tools": self.max_tools,
                    "min_confidence": self.min_confidence
                }
            )
            response.raise_for_status()
            data = response.json()
            
            return [Tool(**tool) for tool in data["tools"]]
    
    async def chat(
        self,
        user_message: str,
        system_prompt: str | None = None,
        max_iterations: int = 5
    ) -> dict[str, Any]:
        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })
        
        relevant_tools = await self.get_relevant_tools(user_message)
        
        if not relevant_tools:
            print(f"⚠️  No relevant tools found for query: {user_message}")
            openai_tools = []
        else:
            print(f"🔧 Found {len(relevant_tools)} relevant tools:")
            for tool in relevant_tools:
                print(f"   - {tool.name} ({tool.id})")
            
            openai_tools = [
                self._convert_tool_to_openai_format(tool)
                for tool in relevant_tools
            ]
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.extend(self.conversation_history)
        
        iteration = 0
        tool_calls_made = []
        
        while iteration < max_iterations:
            iteration += 1
            print(f"\n🔄 Iteration {iteration}/{max_iterations}")
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=openai_tools if openai_tools else None,
                tool_choice="auto" if openai_tools else None
            )
            
            assistant_message = response.choices[0].message
            
            if assistant_message.tool_calls:
                print(f"🛠️  OpenAI requested {len(assistant_message.tool_calls)} tool call(s)")
                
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
                    
                    print(f"   📞 Calling: {function_name}")
                    print(f"      Args: {json.dumps(function_args, indent=6)}")
                    
                    result = await self.executor.execute_tool(function_name, function_args)
                    
                    print(f"      ✅ Result: {json.dumps(result, indent=6)}")
                    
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
                print(f"💬 Final response received")
                
                self.conversation_history.append({
                    "role": "assistant",
                    "content": assistant_message.content
                })
                
                return {
                    "response": assistant_message.content,
                    "tool_calls": tool_calls_made,
                    "iterations": iteration,
                    "tools_available": len(relevant_tools)
                }
        
        print(f"⚠️  Max iterations ({max_iterations}) reached")
        return {
            "response": "Max iterations reached. Please try again with a simpler request.",
            "tool_calls": tool_calls_made,
            "iterations": iteration,
            "tools_available": len(relevant_tools)
        }
    
    def reset_conversation(self):
        self.conversation_history = []
        self.executor.clear_history()
    
    def get_conversation_history(self) -> list[dict]:
        return self.conversation_history
    
    def get_execution_history(self) -> list[dict]:
        return self.executor.get_execution_history()
