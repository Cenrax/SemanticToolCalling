import asyncio
import sys

sys.path.insert(0, "/Users/subham/Desktop/codes/toolsemantic")

from src.core.logging import logger
from src.database.redis_client import redis_client
from src.database.vector_store import VectorStore
from src.tools.registry import ToolRegistry


async def test_connection() -> None:
    try:
        logger.info("Testing Redis connection")
        await redis_client.connect()
        
        await redis_client.client.ping()
        logger.info("✓ Redis connection successful")
        
        registry = ToolRegistry(redis_client)
        tools = await registry.get_all_tools()
        logger.info(f"✓ Found {len(tools)} tools in registry")
        
        vector_store = VectorStore(redis_client)
        index_exists = await vector_store.index_exists()
        logger.info(f"✓ Vector index exists: {index_exists}")
        
        if index_exists:
            index_info = await vector_store.get_index_info()
            logger.info(f"✓ Index info: {index_info}")
        
        await redis_client.disconnect()
        logger.info("✓ All tests passed!")
        
    except Exception as e:
        logger.error(f"✗ Test failed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(test_connection())
