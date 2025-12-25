import asyncio
import redis.asyncio as redis

async def test():
    client = await redis.from_url("redis://localhost:6379", decode_responses=True)
    
    # Test basic connection
    print("Testing PING:", await client.ping())
    
    # Test if FT commands are available
    try:
        result = await client.execute_command("FT._LIST")
        print("FT._LIST result:", result)
    except Exception as e:
        print("FT._LIST error:", e)
    
    # Try creating a simple index with raw command
    try:
        await client.execute_command("FT.DROPINDEX", "test_idx", "DD")
    except:
        pass
    
    try:
        result = await client.execute_command(
            "FT.CREATE", "test_idx",
            "ON", "JSON",
            "PREFIX", "1", "test:",
            "SCHEMA",
            "$.name", "AS", "name", "TEXT"
        )
        print("Index creation result:", result)
    except Exception as e:
        print("Index creation error:", e)
    
    await client.close()

if __name__ == "__main__":
    asyncio.run(test())
