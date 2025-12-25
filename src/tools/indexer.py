from datetime import datetime

from src.core.exceptions import IndexCreationError
from src.core.logging import logger
from src.core.models import Tool, ToolsetMetadata
from src.database.vector_store import VectorStore
from src.embeddings.batch_processor import BatchEmbeddingProcessor
from src.tools.registry import ToolRegistry
from src.tools.schema import ToolValidator


class ToolIndexer:
    def __init__(
        self,
        registry: ToolRegistry,
        vector_store: VectorStore,
        batch_processor: BatchEmbeddingProcessor,
    ) -> None:
        self.registry = registry
        self.vector_store = vector_store
        self.batch_processor = batch_processor

    async def index_tools(self, tools: list[Tool], force: bool = False) -> ToolsetMetadata:
        is_valid, errors = ToolValidator.validate_tools(tools)
        if not is_valid:
            raise IndexCreationError(f"Tool validation failed: {errors}")

        toolset_hash = self.registry.generate_toolset_hash(tools)
        
        existing_metadata = await self.registry.get_toolset_metadata(toolset_hash)
        if existing_metadata and not force:
            logger.info(
                "Toolset already indexed",
                extra={"hash": toolset_hash, "indexed_at": existing_metadata.indexed_at},
            )
            return existing_metadata

        logger.info("Starting tool indexing", extra={"tool_count": len(tools), "hash": toolset_hash})

        for tool in tools:
            await self.registry.add_tool(tool)

        if not await self.vector_store.index_exists():
            await self.vector_store.create_index()

        logger.info("Generating embeddings for all tools")
        all_embeddings = await self.batch_processor.process_tools_batch(tools)

        logger.info("Indexing embeddings in vector store", extra={"embedding_count": len(all_embeddings)})
        indexed_count = await self.vector_store.bulk_add_embeddings(all_embeddings)

        metadata = ToolsetMetadata(
            hash=toolset_hash,
            tool_count=len(tools),
            version="1.0.0",
            indexed_at=datetime.utcnow(),
            embedding_count=indexed_count,
        )
        await self.registry.save_toolset_metadata(metadata)

        logger.info(
            "Tool indexing complete",
            extra={
                "hash": toolset_hash,
                "tool_count": len(tools),
                "embedding_count": indexed_count,
            },
        )

        return metadata

    async def reindex_tool(self, tool: Tool) -> bool:
        try:
            ToolValidator.validate_tool(tool)

            await self.vector_store.delete_tool_embeddings(tool.id)

            embeddings = await self.batch_processor.process_single_tool(tool)

            await self.vector_store.bulk_add_embeddings(embeddings)

            await self.registry.update_tool(tool)

            logger.info("Tool reindexed successfully", extra={"tool_id": tool.id})
            return True
        except Exception as e:
            logger.error("Failed to reindex tool", extra={"tool_id": tool.id, "error": str(e)})
            raise

    async def delete_tool_index(self, tool_id: str) -> bool:
        try:
            await self.vector_store.delete_tool_embeddings(tool_id)
            await self.registry.delete_tool(tool_id)
            logger.info("Tool index deleted", extra={"tool_id": tool_id})
            return True
        except Exception as e:
            logger.error("Failed to delete tool index", extra={"tool_id": tool_id, "error": str(e)})
            raise
