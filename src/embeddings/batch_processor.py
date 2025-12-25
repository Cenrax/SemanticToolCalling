import asyncio
from typing import Any

from tenacity import retry, stop_after_attempt, wait_exponential

from src.core.config import settings
from src.core.logging import logger
from src.core.models import Tool, ToolEmbedding
from src.embeddings.generator import EmbeddingGenerator


class BatchEmbeddingProcessor:
    def __init__(self, generator: EmbeddingGenerator | None = None) -> None:
        self.generator = generator or EmbeddingGenerator()
        self.batch_size = settings.embedding_batch_size
        self.max_retries = settings.embedding_max_retries

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def process_tools_batch(self, tools: list[Tool]) -> list[ToolEmbedding]:
        all_embeddings: list[ToolEmbedding] = []
        
        logger.info("Starting batch embedding processing", extra={"tool_count": len(tools)})

        texts_to_embed: list[tuple[str, dict[str, Any]]] = []
        
        for tool in tools:
            tool_text = f"{tool.name} - {tool.description}"
            texts_to_embed.append((tool_text, {
                "tool_id": tool.id,
                "component_type": "tool",
                "component_id": None,
            }))

            for param in tool.parameters:
                param_text = f"{param.name}: {param.type.value} - {param.description}"
                texts_to_embed.append((param_text, {
                    "tool_id": tool.id,
                    "component_type": "parameter",
                    "component_id": param.name,
                }))

            return_text = f"Returns: {tool.return_type.description}"
            texts_to_embed.append((return_text, {
                "tool_id": tool.id,
                "component_type": "return",
                "component_id": None,
            }))

            for idx, example in enumerate(tool.examples):
                example_text = f"{example.description} - {example.code}"
                texts_to_embed.append((example_text, {
                    "tool_id": tool.id,
                    "component_type": "example",
                    "component_id": str(idx),
                }))

        for i in range(0, len(texts_to_embed), self.batch_size):
            batch = texts_to_embed[i:i + self.batch_size]
            texts = [item[0] for item in batch]
            metadata = [item[1] for item in batch]
            
            logger.info(
                "Processing embedding batch",
                extra={"batch_num": i // self.batch_size + 1, "batch_size": len(texts)},
            )
            
            embeddings = await self.generator.generate_batch_embeddings(texts)
            
            for embedding_vec, meta in zip(embeddings, metadata):
                all_embeddings.append(
                    ToolEmbedding(
                        tool_id=meta["tool_id"],
                        component_type=meta["component_type"],
                        component_id=meta["component_id"],
                        text=texts[metadata.index(meta)],
                        embedding=embedding_vec,
                    )
                )
            
            await asyncio.sleep(0.1)

        logger.info(
            "Batch processing complete",
            extra={"total_embeddings": len(all_embeddings), "tool_count": len(tools)},
        )

        return all_embeddings

    async def process_single_tool(self, tool: Tool) -> list[ToolEmbedding]:
        return await self.generator.generate_tool_embeddings(tool)
