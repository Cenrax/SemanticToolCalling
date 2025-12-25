import numpy as np
from typing import Any
import redis

from src.core.config import settings
from src.core.exceptions import IndexCreationError, SearchError
from src.core.logging import logger
from src.core.models import Tool, ToolEmbedding, SearchResult
from src.database.redis_client import RedisClient


class VectorStore:
    def __init__(self, redis_client: RedisClient) -> None:
        self.redis = redis_client
        self.index_name = "idx:tools"
        self.vector_field = "embedding"

    async def create_index(self) -> None:
        try:
            sync_client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                password=settings.redis_password if settings.redis_password else None,
                decode_responses=True
            )

            cmd = [
                "FT.CREATE", self.index_name,
                "ON", "JSON",
                "PREFIX", "1", "tool:embedding:",
                "SCHEMA",
                "$.tool_id", "AS", "tool_id", "TEXT",
                "$.name", "AS", "name", "TEXT",
                "$.description", "AS", "description", "TEXT",
                "$.component_type", "AS", "component_type", "TEXT",
                "$.category", "AS", "category", "TAG",
                "$.tags[*]", "AS", "tags", "TAG",
                "$.usage_count", "AS", "usage_count", "NUMERIC",
                "$.embedding", "AS", "embedding", "VECTOR", "HNSW", "6",
                "TYPE", "FLOAT32",
                "DIM", str(settings.vector_dimensions),
                "DISTANCE_METRIC", "COSINE",
            ]
            
            sync_client.execute_command(*cmd)
            sync_client.close()
            logger.info("Vector index created successfully", extra={"index": self.index_name})
        except Exception as e:
            error_msg = str(e)
            if "Index already exists" in error_msg:
                logger.info("Index already exists", extra={"index": self.index_name})
            else:
                logger.error("Failed to create index", extra={"error": error_msg})
                raise IndexCreationError(f"Failed to create vector index: {e}")

    async def index_exists(self) -> bool:
        try:
            await self.redis.client.ft(self.index_name).info()
            return True
        except Exception:
            return False

    async def drop_index(self) -> None:
        try:
            await self.redis.client.ft(self.index_name).dropindex(delete_documents=True)
            logger.info("Index dropped", extra={"index": self.index_name})
        except Exception as e:
            logger.warning("Failed to drop index", extra={"error": str(e)})

    async def add_embedding(self, embedding: ToolEmbedding) -> bool:
        try:
            key = f"tool:embedding:{embedding.tool_id}:{embedding.component_type}"
            if embedding.component_id:
                key += f":{embedding.component_id}"

            # Convert numpy array or bytes to list for JSON serialization
            embedding_list = embedding.embedding
            if isinstance(embedding_list, np.ndarray):
                embedding_list = embedding_list.tolist()
            elif isinstance(embedding_list, bytes):
                embedding_list = np.frombuffer(embedding_list, dtype=np.float32).tolist()
            
            data = {
                "tool_id": embedding.tool_id,
                "component_type": embedding.component_type,
                "component_id": embedding.component_id or "",
                "text": embedding.text,
                "embedding": embedding_list,
                "name": "",
                "description": embedding.text,
                "category": "",
                "tags": [],
                "usage_count": 0,
            }

            await self.redis.client.json().set(key, "$", data)
            logger.debug("Embedding indexed", extra={"key": key})
            return True
        except Exception as e:
            logger.error("Failed to add embedding", extra={"error": str(e)})
            raise

    async def bulk_add_embeddings(self, embeddings: list[ToolEmbedding]) -> int:
        count = 0
        for embedding in embeddings:
            if await self.add_embedding(embedding):
                count += 1
        logger.info("Bulk embeddings indexed", extra={"count": count, "total": len(embeddings)})
        return count

    async def search(
        self,
        query_embedding: list[float],
        k: int = 10,
        category: str | None = None,
        tags: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        try:
            from redis.commands.search.query import Query

            query_vector = np.array(query_embedding, dtype=np.float32).tobytes()

            base_query = f"*=>[KNN {k} @embedding $vector AS score]"
            
            filters = []
            if category:
                filters.append(f"@category:{{{category}}}")
            if tags:
                tag_filter = "|".join(tags)
                filters.append(f"@tags:{{{tag_filter}}}")
            
            if filters:
                base_query = f"({' '.join(filters)})=>[KNN {k} @embedding $vector AS score]"

            query = (
                Query(base_query)
                .return_fields("tool_id", "component_type", "component_id", "text", "score")
                .sort_by("score")
                .paging(0, k)
                .dialect(2)
            )

            results = await self.redis.client.ft(self.index_name).search(
                query, query_params={"vector": query_vector}
            )

            parsed_results = []
            for doc in results.docs:
                try:
                    parsed_results.append({
                        "tool_id": getattr(doc, "tool_id", None),
                        "component_type": getattr(doc, "component_type", None),
                        "component_id": getattr(doc, "component_id", None),
                        "text": getattr(doc, "text", ""),
                        "score": float(getattr(doc, "score", 1.0)),
                    })
                except Exception as doc_error:
                    logger.warning("Failed to parse document", extra={"error": str(doc_error), "doc_id": doc.id})
                    continue
            
            return parsed_results
        except Exception as e:
            logger.error("Vector search failed", extra={"error": str(e)})
            raise SearchError(f"Vector search failed: {e}")

    async def get_tool_embeddings(self, tool_id: str) -> list[dict[str, Any]]:
        try:
            pattern = f"tool:embedding:{tool_id}:*"
            keys = await self.redis.keys(pattern)
            
            embeddings = []
            for key in keys:
                data = await self.redis.client.json().get(key)
                if data:
                    embeddings.append(data)
            
            return embeddings
        except Exception as e:
            logger.error("Failed to get tool embeddings", extra={"tool_id": tool_id, "error": str(e)})
            raise

    async def delete_tool_embeddings(self, tool_id: str) -> int:
        try:
            pattern = f"tool:embedding:{tool_id}:*"
            keys = await self.redis.keys(pattern)
            if keys:
                return await self.redis.delete(*keys)
            return 0
        except Exception as e:
            logger.error("Failed to delete embeddings", extra={"tool_id": tool_id, "error": str(e)})
            raise

    async def get_index_info(self) -> dict[str, Any]:
        try:
            info = await self.redis.client.ft(self.index_name).info()
            return {
                "num_docs": info.get("num_docs", 0),
                "num_terms": info.get("num_terms", 0),
                "num_records": info.get("num_records", 0),
                "inverted_sz_mb": info.get("inverted_sz_mb", 0),
                "vector_index_sz_mb": info.get("vector_index_sz_mb", 0),
            }
        except Exception as e:
            logger.error("Failed to get index info", extra={"error": str(e)})
            return {}
