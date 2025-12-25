import asyncio
import os
from dotenv import load_dotenv
from src.agent.openai_client import OpenAIToolAgent


async def demo_single_query():
    print("\n" + "="*80)
    print("DEMO 1: Single Query - Deploy and Notify")
    print("="*80)
    
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("❌ Error: OPENAI_API_KEY not found in environment")
        return
    
    agent = OpenAIToolAgent(
        openai_api_key=api_key,
        tool_registry_url="http://localhost:8000",
        model="gpt-5.1",
        max_tools=10,
        min_confidence=0.7
    )
    
    system_prompt = """You are a helpful DevOps assistant. When users ask you to perform tasks,
use the available tools to accomplish them. Always execute the tools and provide clear feedback."""
    
    user_query = "Deploy my api-service application version 2.1.0 to production and send a slack message to #engineering channel saying deployment is complete"
    
    print(f"\n👤 User: {user_query}\n")
    
    result = await agent.chat(
        user_message=user_query,
        system_prompt=system_prompt,
        max_iterations=5
    )
    
    print(f"\n🤖 Assistant: {result['response']}")
    print(f"\n📊 Stats:")
    print(f"   - Tools available: {result['tools_available']}")
    print(f"   - Tool calls made: {len(result['tool_calls'])}")
    print(f"   - Iterations: {result['iterations']}")
    
    if result['tool_calls']:
        print(f"\n🔧 Tool Execution Summary:")
        for i, call in enumerate(result['tool_calls'], 1):
            print(f"   {i}. {call['tool']}")


async def demo_multi_turn_conversation():
    print("\n" + "="*80)
    print("DEMO 2: Multi-turn Conversation")
    print("="*80)
    
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("❌ Error: OPENAI_API_KEY not found in environment")
        return
    
    agent = OpenAIToolAgent(
        openai_api_key=api_key,
        tool_registry_url="http://localhost:8000",
        model="gpt-5.1"
    )
    
    system_prompt = """You are a helpful project management assistant. Help users manage their projects,
create issues, and track progress using the available tools."""
    
    queries = [
        "Create a new issue titled 'Fix login bug' with description 'Users cannot login with email' in project proj-123",
        "Now update that issue status to in_progress",
        "Great! Now create a sprint called 'Sprint 15' starting 2024-02-01 and ending 2024-02-14"
    ]
    
    for i, query in enumerate(queries, 1):
        print(f"\n{'─'*80}")
        print(f"Turn {i}/3")
        print(f"{'─'*80}")
        print(f"\n👤 User: {query}\n")
        
        result = await agent.chat(
            user_message=query,
            system_prompt=system_prompt,
            max_iterations=3
        )
        
        print(f"\n🤖 Assistant: {result['response']}")
        
        await asyncio.sleep(1)


async def demo_complex_workflow():
    print("\n" + "="*80)
    print("DEMO 3: Complex Workflow - Full Development Cycle")
    print("="*80)
    
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("❌ Error: OPENAI_API_KEY not found in environment")
        return
    
    agent = OpenAIToolAgent(
        openai_api_key=api_key,
        tool_registry_url="http://localhost:8000",
        model="gpt-5.1",
        max_tools=15
    )
    
    system_prompt = """You are an expert DevOps engineer. Help automate development workflows
by using the available tools. Execute tasks efficiently and provide clear status updates."""
    
    user_query = """I need to:
1. Clone the repository from https://github.com/company/api-service.git
2. Run the test suite for the project at /tmp/repo
3. If tests pass, build a docker image tagged as api-service:v2.1.0
4. Deploy the application to staging environment
5. Send an email to team@company.com with subject 'Deployment Complete' and body 'API service v2.1.0 deployed to staging'
"""
    
    print(f"\n👤 User: {user_query}\n")
    
    result = await agent.chat(
        user_message=user_query,
        system_prompt=system_prompt,
        max_iterations=10
    )
    
    print(f"\n🤖 Assistant: {result['response']}")
    print(f"\n📊 Workflow Stats:")
    print(f"   - Tools available: {result['tools_available']}")
    print(f"   - Tool calls executed: {len(result['tool_calls'])}")
    print(f"   - Iterations needed: {result['iterations']}")
    
    if result['tool_calls']:
        print(f"\n🔧 Execution Timeline:")
        for i, call in enumerate(result['tool_calls'], 1):
            print(f"   {i}. {call['tool']}")
            print(f"      Status: {call['result'].get('status', 'unknown')}")


async def demo_interactive():
    print("\n" + "="*80)
    print("DEMO 4: Interactive Conversation")
    print("="*80)
    print("\nType your requests (or 'quit' to exit, 'reset' to clear history)\n")
    
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("❌ Error: OPENAI_API_KEY not found in environment")
        return
    
    agent = OpenAIToolAgent(
        openai_api_key=api_key,
        tool_registry_url="http://localhost:8000",
        model="gpt-5.1"
    )
    
    system_prompt = """You are a versatile AI assistant with access to various tools for development,
communication, project management, and more. Help users accomplish their tasks efficiently."""
    
    while True:
        try:
            user_input = input("\n👤 You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() == 'quit':
                print("\n👋 Goodbye!")
                break
            
            if user_input.lower() == 'reset':
                agent.reset_conversation()
                print("\n🔄 Conversation history cleared")
                continue
            
            print()
            result = await agent.chat(
                user_message=user_input,
                system_prompt=system_prompt,
                max_iterations=5
            )
            
            print(f"\n🤖 Assistant: {result['response']}")
            
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")


async def main():
    print("\n" + "="*80)
    print("OpenAI Tool Agent - Semantic Tool Registry Integration")
    print("="*80)
    
    print("\nAvailable demos:")
    print("1. Single query (deploy + notify)")
    print("2. Multi-turn conversation (project management)")
    print("3. Complex workflow (full dev cycle)")
    print("4. Interactive mode")
    print("5. Run all demos")
    
    choice = input("\nSelect demo (1-5): ").strip()
    
    if choice == "1":
        await demo_single_query()
    elif choice == "2":
        await demo_multi_turn_conversation()
    elif choice == "3":
        await demo_complex_workflow()
    elif choice == "4":
        await demo_interactive()
    elif choice == "5":
        await demo_single_query()
        await asyncio.sleep(2)
        await demo_multi_turn_conversation()
        await asyncio.sleep(2)
        await demo_complex_workflow()
    else:
        print("Invalid choice. Running demo 1...")
        await demo_single_query()


if __name__ == "__main__":
    asyncio.run(main())
