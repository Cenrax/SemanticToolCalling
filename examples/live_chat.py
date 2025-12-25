import asyncio
import os
import json
from dotenv import load_dotenv
from src.agent.openai_client import OpenAIToolAgent


async def live_conversation():
    print("\n" + "="*80)
    print("🤖 LIVE CONVERSATION - OpenAI Agent with Semantic Tool Registry")
    print("="*80)
    print("\nCommands:")
    print("  • Type your query to chat with the agent")
    print("  • 'reset' - Clear conversation history")
    print("  • 'quit' - Exit the chat")
    print("="*80)
    
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("\n❌ Error: OPENAI_API_KEY not found in .env file")
        print("\nPlease ensure your .env file contains:")
        print("OPENAI_API_KEY=your_actual_api_key_here")
        return
    
    agent = OpenAIToolAgent(
        openai_api_key=api_key,
        tool_registry_url="http://localhost:8000",
        model="gpt-5.1",
        max_tools=10,
        min_confidence=0.7
    )
    
    system_prompt = """You are a helpful AI assistant with access to various tools for development,
communication, project management, database operations, and more. When users ask you to perform tasks,
use the available tools to accomplish them efficiently. Always provide clear feedback about what you did."""
    
    print("\n✅ Agent initialized and ready!\n")
    
    while True:
        try:
            print("─" * 80)
            user_input = input("\n👤 You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() == 'quit':
                print("\n👋 Goodbye!\n")
                break
            
            if user_input.lower() == 'reset':
                agent.reset_conversation()
                print("\n🔄 Conversation history cleared\n")
                continue
            
            print()
            
            print("⏳ Searching for relevant tools...")
            
            relevant_tools = await agent.get_relevant_tools(user_input)
            
            if relevant_tools:
                print(f"\n🔧 Found {len(relevant_tools)} relevant tool(s):")
                for i, tool in enumerate(relevant_tools, 1):
                    print(f"   {i}. {tool.name}")
                    print(f"      ID: {tool.id}")
                    print(f"      Category: {tool.category.value}")
            else:
                print("\n⚠️  No specific tools found - using general conversation mode")
            
            print("\n🤖 Calling OpenAI...\n")
            
            result = await chat_with_live_feedback(
                agent=agent,
                user_message=user_input,
                system_prompt=system_prompt,
                relevant_tools=relevant_tools
            )
            
            print("\n" + "─" * 80)
            print("💬 AI Response:")
            print("─" * 80)
            print(f"\n{result['response']}\n")
            
            if result['tool_calls']:
                print(f"📊 Summary: {len(result['tool_calls'])} tool(s) executed in {result['iterations']} iteration(s)")
            
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!\n")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")
            print("\nTroubleshooting:")
            print("  • Ensure API server is running: uvicorn src.api.main:app --reload")
            print("  • Ensure Redis is running: docker-compose up -d redis")
            print("  • Check your OpenAI API key is valid\n")


async def chat_with_live_feedback(
    agent: OpenAIToolAgent,
    user_message: str,
    system_prompt: str,
    relevant_tools: list,
    max_iterations: int = 5
):
    agent.conversation_history.append({
        "role": "user",
        "content": user_message
    })
    
    if relevant_tools:
        openai_tools = [
            agent._convert_tool_to_openai_format(tool)
            for tool in relevant_tools
        ]
    else:
        openai_tools = []
    
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(agent.conversation_history)
    
    iteration = 0
    tool_calls_made = []
    
    while iteration < max_iterations:
        iteration += 1
        
        response = agent.client.chat.completions.create(
            model=agent.model,
            messages=messages,
            tools=openai_tools if openai_tools else None,
            tool_choice="auto" if openai_tools else None
        )
        
        assistant_message = response.choices[0].message
        
        if assistant_message.tool_calls:
            print(f"🛠️  OpenAI requesting {len(assistant_message.tool_calls)} tool call(s):\n")
            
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
            
            for idx, tool_call in enumerate(assistant_message.tool_calls, 1):
                function_name = tool_call.function.name
                function_args = json.loads(tool_call.function.arguments)
                
                print(f"   📞 Tool Call #{idx}: {function_name}")
                print(f"      Arguments:")
                for key, value in function_args.items():
                    print(f"        • {key}: {value}")
                
                result = await agent.executor.execute_tool(function_name, function_args)
                
                print(f"      ✅ Executed successfully")
                print(f"      Result: {result.get('status', 'N/A')}")
                if 'message' in result:
                    print(f"      Message: {result['message']}")
                print()
                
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
            agent.conversation_history.append({
                "role": "assistant",
                "content": assistant_message.content
            })
            
            return {
                "response": assistant_message.content,
                "tool_calls": tool_calls_made,
                "iterations": iteration,
                "tools_available": len(relevant_tools)
            }
    
    return {
        "response": "Max iterations reached. Please try again with a simpler request.",
        "tool_calls": tool_calls_made,
        "iterations": iteration,
        "tools_available": len(relevant_tools)
    }


if __name__ == "__main__":
    asyncio.run(live_conversation())
