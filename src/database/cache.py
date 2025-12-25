import hashlib
import json
from typing import Any

from src.core.config import settings
from src.core.logging import logger
from src.database.redis_client import RedisClient


class QueryCache:
    def __init__(self, redis_client: RedisClient) -> None:
        self.redis = redis_client
        self.prefix = "cache:query:"
        self.ttl = settings.cache_ttl

    def _generate_cache_key(self, query: str, filters: dict[str, Any] | None = None) -> str:
        cache_data = {"query": query, "filters": filters or {}}
        cache_str = json.dumps(cache_data, sort_keys=True)
        hash_obj = hashlib.sha256(cache_str.encode())
        return f"{self.prefix}{hash_obj.hexdigest()}"

    async def get(self, query: str, filters: dict[str, Any] | None = None) -> dict[str, Any] | None:
        try:
            key = self._generate_cache_key(query, filters)
            cached = await self.redis.get_json(key)
            
            if cached:
                logger.debug("Cache hit", extra={"query": query})
                return cached
            
            logger.debug("Cache miss", extra={"query": query})
            return None
        except Exception as e:
            logger.warning("Cache get failed", extra={"error": str(e)})
            return None

    async def set(
        self, query: str, results: dict[str, Any], filters: dict[str, Any] | None = None
    ) -> bool:
        try:
            key = self._generate_cache_key(query, filters)
            return await self.redis.set_json(key, results, ex=self.ttl)
        except Exception as e:
            logger.warning("Cache set failed", extra={"error": str(e)})
            return False

    async def invalidate(self, query: str, filters: dict[str, Any] | None = None) -> bool:
        try:
            key = self._generate_cache_key(query, filters)
            result = await self.redis.delete(key)
            return result > 0
        except Exception as e:
            logger.warning("Cache invalidate failed", extra={"error": str(e)})
            return False

    async def clear_all(self) -> int:
        try:
            keys = await self.redis.keys(f"{self.prefix}*")
            if keys:
                return await self.redis.delete(*keys)
            return 0
        except Exception as e:
            logger.error("Failed to clear cache", extra={"error": str(e)})
            return 0

    async def get_stats(self) -> dict[str, int]:
        try:
            keys = await self.redis.keys(f"{self.prefix}*")
            return {
                "total_cached_queries": len(keys),
                "cache_size_bytes": sum(
                    [len(json.dumps(await self.redis.get_json(key))) for key in keys if await self.redis.get_json(key)]
                ),
            }
        except Exception as e:
            logger.error("Failed to get cache stats", extra={"error": str(e)})
            return {"total_cached_queries": 0, "cache_size_bytes": 0}
