from datetime import datetime

from src.core.logging import logger
from src.core.models import Tool, ToolEmbedding
from src.embeddings.providers import EmbeddingProvider, EmbeddingProviderFactory


class EmbeddingGenerator:
    def __init__(self, provider: EmbeddingProvider | None = None) -> None:
        self.provider = provider or EmbeddingProviderFactory.create_provider("openai")

    async def generate_tool_embeddings(self, tool: Tool) -> list[ToolEmbedding]:
        embeddings: list[ToolEmbedding] = []

        tool_text = f"{tool.name} - {tool.description}"
        tool_embedding = await self._generate_single_embedding(tool_text)
        embeddings.append(
            ToolEmbedding(
                tool_id=tool.id,
                component_type="tool",
                component_id=None,
                text=tool_text,
                embedding=tool_embedding,
            )
        )

        for param in tool.parameters:
            param_text = f"{param.name}: {param.type.value} - {param.description}"
            param_embedding = await self._generate_single_embedding(param_text)
            embeddings.append(
                ToolEmbedding(
                    tool_id=tool.id,
                    component_type="parameter",
                    component_id=param.name,
                    text=param_text,
                    embedding=param_embedding,
                )
            )

        return_text = f"Returns: {tool.return_type.description}"
        return_embedding = await self._generate_single_embedding(return_text)
        embeddings.append(
            ToolEmbedding(
                tool_id=tool.id,
                component_type="return",
                component_id=None,
                text=return_text,
                embedding=return_embedding,
            )
        )

        for idx, example in enumerate(tool.examples):
            example_text = f"{example.description} - {example.code}"
            example_embedding = await self._generate_single_embedding(example_text)
            embeddings.append(
                ToolEmbedding(
                    tool_id=tool.id,
                    component_type="example",
                    component_id=str(idx),
                    text=example_text,
                    embedding=example_embedding,
                )
            )

        logger.info(
            "Generated tool embeddings",
            extra={"tool_id": tool.id, "embedding_count": len(embeddings)},
        )

        return embeddings

    async def generate_query_embedding(self, query: str) -> list[float]:
        return await self._generate_single_embedding(query)

    async def _generate_single_embedding(self, text: str) -> list[float]:
        embeddings = await self.provider.generate_embeddings([text])
        return embeddings[0]

    async def generate_batch_embeddings(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        
        return await self.provider.generate_embeddings(texts)
