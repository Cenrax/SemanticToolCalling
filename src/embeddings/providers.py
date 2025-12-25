from abc import ABC, abstractmethod
from typing import Protocol

from openai import AsyncOpenAI

from src.core.config import settings
from src.core.exceptions import EmbeddingGenerationError
from src.core.logging import logger


class EmbeddingProvider(Protocol):
    async def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        ...

    @property
    def dimensions(self) -> int:
        ...


class OpenAIEmbeddingProvider:
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.embedding_model
        self.client = AsyncOpenAI(
            api_key=self.api_key,
            organization=settings.openai_org_id,
        )
        self._dimensions = settings.vector_dimensions

    async def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        try:
            response = await self.client.embeddings.create(
                input=texts,
                model=self.model,
            )
            
            embeddings = [item.embedding for item in response.data]
            
            logger.info(
                "Generated embeddings",
                extra={
                    "count": len(embeddings),
                    "model": self.model,
                    "total_tokens": response.usage.total_tokens,
                },
            )
            
            return embeddings
        except Exception as e:
            logger.error("Failed to generate embeddings", extra={"error": str(e), "count": len(texts)})
            raise EmbeddingGenerationError(f"OpenAI embedding generation failed: {e}")

    @property
    def dimensions(self) -> int:
        return self._dimensions


class EmbeddingProviderFactory:
    @staticmethod
    def create_provider(provider_type: str = "openai") -> EmbeddingProvider:
        if provider_type == "openai":
            return OpenAIEmbeddingProvider()
        else:
            raise ValueError(f"Unsupported embedding provider: {provider_type}")
