import json
from typing import Any

import redis.asyncio as aioredis
from redis.asyncio import Redis
from redis.asyncio.connection import ConnectionPool

from src.core.config import settings
from src.core.exceptions import RedisConnectionError
from src.core.logging import logger


class RedisClient:
    def __init__(self) -> None:
        self._pool: ConnectionPool | None = None
        self._client: Redis | None = None

    async def connect(self) -> None:
        try:
            self._pool = ConnectionPool.from_url(
                settings.redis_url,
                max_connections=settings.redis_max_connections,
                decode_responses=True,
            )
            self._client = Redis(connection_pool=self._pool)
            await self._client.ping()
            logger.info("Redis connection established", extra={"host": settings.redis_host})
        except Exception as e:
            logger.error("Failed to connect to Redis", extra={"error": str(e)})
            raise RedisConnectionError(f"Failed to connect to Redis: {e}")

    async def disconnect(self) -> None:
        if self._client:
            await self._client.aclose()
            logger.info("Redis connection closed")

    @property
    def client(self) -> Redis:
        if not self._client:
            raise RedisConnectionError("Redis client not initialized. Call connect() first.")
        return self._client

    async def set_json(self, key: str, value: dict[str, Any], ex: int | None = None) -> bool:
        try:
            result = await self.client.set(key, json.dumps(value), ex=ex)
            return bool(result)
        except Exception as e:
            logger.error("Failed to set JSON", extra={"key": key, "error": str(e)})
            raise

    async def get_json(self, key: str) -> dict[str, Any] | None:
        try:
            value = await self.client.get(key)
            return json.loads(value) if value else None
        except Exception as e:
            logger.error("Failed to get JSON", extra={"key": key, "error": str(e)})
            raise

    async def delete(self, *keys: str) -> int:
        try:
            return await self.client.delete(*keys)
        except Exception as e:
            logger.error("Failed to delete keys", extra={"keys": keys, "error": str(e)})
            raise

    async def exists(self, *keys: str) -> int:
        try:
            return await self.client.exists(*keys)
        except Exception as e:
            logger.error("Failed to check existence", extra={"keys": keys, "error": str(e)})
            raise

    async def keys(self, pattern: str) -> list[str]:
        try:
            return await self.client.keys(pattern)
        except Exception as e:
            logger.error("Failed to get keys", extra={"pattern": pattern, "error": str(e)})
            raise

    async def hset(self, name: str, mapping: dict[str, Any]) -> int:
        try:
            return await self.client.hset(name, mapping=mapping)
        except Exception as e:
            logger.error("Failed to hset", extra={"name": name, "error": str(e)})
            raise

    async def hgetall(self, name: str) -> dict[str, Any]:
        try:
            return await self.client.hgetall(name)
        except Exception as e:
            logger.error("Failed to hgetall", extra={"name": name, "error": str(e)})
            raise

    async def expire(self, key: str, seconds: int) -> bool:
        try:
            return await self.client.expire(key, seconds)
        except Exception as e:
            logger.error("Failed to set expiry", extra={"key": key, "error": str(e)})
            raise


redis_client = RedisClient()
