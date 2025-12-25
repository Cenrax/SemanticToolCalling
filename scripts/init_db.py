import asyncio
import sys

sys.path.insert(0, "/Users/subham/Desktop/codes/toolsemantic")

from src.core.logging import logger
from src.database.redis_client import redis_client
from src.database.vector_store import VectorStore
from src.embeddings.batch_processor import BatchEmbeddingProcessor
from src.embeddings.generator import EmbeddingGenerator
from src.tools.indexer import ToolIndexer
from src.tools.mock_tools import create_mock_tools
from src.tools.registry import ToolRegistry


async def main() -> None:
    try:
        logger.info("Starting database initialization")

        await redis_client.connect()

        registry = ToolRegistry(redis_client)
        vector_store = VectorStore(redis_client)
        embedding_generator = EmbeddingGenerator()
        batch_processor = BatchEmbeddingProcessor(embedding_generator)
        indexer = ToolIndexer(registry, vector_store, batch_processor)

        logger.info("Creating vector index")
        await vector_store.create_index()

        logger.info("Loading mock tools")
        tools = create_mock_tools()
        logger.info(f"Loaded {len(tools)} tools")

        logger.info("Indexing tools")
        metadata = await indexer.index_tools(tools, force=True)

        logger.info(
            "Database initialization complete",
            extra={
                "tool_count": metadata.tool_count,
                "embedding_count": metadata.embedding_count,
                "hash": metadata.hash,
            },
        )

        index_info = await vector_store.get_index_info()
        logger.info("Vector index info", extra=index_info)

    except Exception as e:
        logger.error("Database initialization failed", extra={"error": str(e)})
        raise
    finally:
        await redis_client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
