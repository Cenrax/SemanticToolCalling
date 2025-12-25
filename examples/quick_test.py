import asyncio
import os
import sys
sys.path.insert(0, "/Users/subham/Desktop/codes/toolsemantic")
from dotenv import load_dotenv
from src.agent.openai_client import OpenAIToolAgent


async def quick_test():
    print("\n" + "="*80)
    print("Quick Test - OpenAI Agent with Semantic Tool Registry")
    print("="*80)
    
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("\n❌ Error: OPENAI_API_KEY not found in .env file")
        print("\nPlease ensure your .env file contains:")
        print("OPENAI_API_KEY=your_actual_api_key_here")
        return
    
    print("\n✅ OpenAI API key loaded")
    print("🔧 Initializing agent...")
    
    agent = OpenAIToolAgent(
        openai_api_key=api_key,
        tool_registry_url="http://localhost:8000",
        model="gpt-4.1-mini",
        max_tools=10,
        min_confidence=0.4
    )
    
    print("✅ Agent initialized\n")
    
    test_query = "Deploy my api-service application version 2.0 to staging environment"
    
    print(f"👤 User Query: {test_query}\n")
    print("🔍 Searching for relevant tools...")
    print("🤖 Calling OpenAI...")
    print("⚙️  Executing tools...\n")
    
    try:
        result = await agent.chat(
            user_message=test_query,
            system_prompt="You are a helpful DevOps assistant. Use the available tools to accomplish tasks.",
            max_iterations=5
        )
        
        print("\n" + "="*80)
        print("RESULTS")
        print("="*80)
        
        print(f"\n🤖 Assistant Response:")
        print(f"{result['response']}\n")
        
        print(f"📊 Execution Stats:")
        print(f"   • Tools available: {result['tools_available']}")
        print(f"   • Tool calls made: {len(result['tool_calls'])}")
        print(f"   • Iterations: {result['iterations']}")
        
        if result['tool_calls']:
            print(f"\n🔧 Tools Executed:")
            for i, call in enumerate(result['tool_calls'], 1):
                print(f"   {i}. {call['tool']}")
                print(f"      Arguments: {call['arguments']}")
                print(f"      Result: {call['result'].get('status', 'N/A')}")
        
        print("\n✅ Test completed successfully!")
        
    except Exception as e:
        print(f"\n❌ Error during test: {e}")
        print("\nTroubleshooting:")
        print("1. Ensure API server is running: uvicorn src.api.main:app --reload")
        print("2. Ensure Redis is running: docker-compose up -d redis")
        print("3. Ensure database is initialized: python scripts/init_db.py")
        print("4. Check your OpenAI API key is valid")


if __name__ == "__main__":
    print("\n🚀 Starting quick test...")
    asyncio.run(quick_test())
