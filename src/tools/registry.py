import hashlib
import json
from datetime import datetime
from typing import Any

from src.core.exceptions import ToolNotFoundError
from src.core.logging import logger
from src.core.models import Tool, ToolsetMetadata
from src.database.redis_client import RedisClient


class ToolRegistry:
    def __init__(self, redis_client: RedisClient) -> None:
        self.redis = redis_client
        self.tool_prefix = "tool:"
        self.toolset_prefix = "toolset:"

    async def add_tool(self, tool: Tool) -> bool:
        try:
            key = f"{self.tool_prefix}{tool.id}"
            tool_data = tool.model_dump(mode="json")
            await self.redis.set_json(key, tool_data)
            logger.info("Tool added to registry", extra={"tool_id": tool.id})
            return True
        except Exception as e:
            logger.error("Failed to add tool", extra={"tool_id": tool.id, "error": str(e)})
            raise

    async def get_tool(self, tool_id: str) -> Tool | None:
        try:
            key = f"{self.tool_prefix}{tool_id}"
            tool_data = await self.redis.get_json(key)
            if tool_data:
                return Tool(**tool_data)
            return None
        except Exception as e:
            logger.error("Failed to get tool", extra={"tool_id": tool_id, "error": str(e)})
            raise

    async def get_all_tools(self) -> list[Tool]:
        try:
            pattern = f"{self.tool_prefix}*"
            keys = await self.redis.keys(pattern)
            
            keys = [k for k in keys if not k.startswith(f"{self.tool_prefix}embedding:")]
            
            tools = []
            for key in keys:
                tool_data = await self.redis.get_json(key)
                if tool_data:
                    tools.append(Tool(**tool_data))
            
            logger.info("Retrieved all tools", extra={"count": len(tools)})
            return tools
        except Exception as e:
            logger.error("Failed to get all tools", extra={"error": str(e)})
            raise

    async def delete_tool(self, tool_id: str) -> bool:
        try:
            key = f"{self.tool_prefix}{tool_id}"
            result = await self.redis.delete(key)
            if result > 0:
                logger.info("Tool deleted", extra={"tool_id": tool_id})
                return True
            return False
        except Exception as e:
            logger.error("Failed to delete tool", extra={"tool_id": tool_id, "error": str(e)})
            raise

    async def update_tool(self, tool: Tool) -> bool:
        try:
            existing = await self.get_tool(tool.id)
            if not existing:
                raise ToolNotFoundError(f"Tool {tool.id} not found")
            
            tool.updated_at = datetime.utcnow()
            return await self.add_tool(tool)
        except Exception as e:
            logger.error("Failed to update tool", extra={"tool_id": tool.id, "error": str(e)})
            raise

    async def tool_exists(self, tool_id: str) -> bool:
        try:
            key = f"{self.tool_prefix}{tool_id}"
            result = await self.redis.exists(key)
            return result > 0
        except Exception as e:
            logger.error("Failed to check tool existence", extra={"tool_id": tool_id, "error": str(e)})
            raise

    def generate_toolset_hash(self, tools: list[Tool]) -> str:
        tool_data = []
        for tool in sorted(tools, key=lambda t: t.id):
            tool_dict = tool.model_dump(mode="json")
            del tool_dict["created_at"]
            del tool_dict["updated_at"]
            del tool_dict["usage_count"]
            del tool_dict["average_latency"]
            tool_data.append(tool_dict)
        
        toolset_str = json.dumps(tool_data, sort_keys=True)
        return hashlib.sha256(toolset_str.encode()).hexdigest()

    async def save_toolset_metadata(self, metadata: ToolsetMetadata) -> bool:
        try:
            key = f"{self.toolset_prefix}{metadata.hash}"
            metadata_data = metadata.model_dump(mode="json")
            await self.redis.set_json(key, metadata_data)
            logger.info("Toolset metadata saved", extra={"hash": metadata.hash})
            return True
        except Exception as e:
            logger.error("Failed to save toolset metadata", extra={"error": str(e)})
            raise

    async def get_toolset_metadata(self, toolset_hash: str) -> ToolsetMetadata | None:
        try:
            key = f"{self.toolset_prefix}{toolset_hash}"
            metadata_data = await self.redis.get_json(key)
            if metadata_data:
                return ToolsetMetadata(**metadata_data)
            return None
        except Exception as e:
            logger.error("Failed to get toolset metadata", extra={"error": str(e)})
            raise

    async def get_tools_by_category(self, category: str) -> list[Tool]:
        try:
            all_tools = await self.get_all_tools()
            return [tool for tool in all_tools if tool.category.value == category]
        except Exception as e:
            logger.error("Failed to get tools by category", extra={"category": category, "error": str(e)})
            raise

    async def get_tools_by_tags(self, tags: list[str]) -> list[Tool]:
        try:
            all_tools = await self.get_all_tools()
            return [
                tool for tool in all_tools 
                if any(tag in tool.tags for tag in tags)
            ]
        except Exception as e:
            logger.error("Failed to get tools by tags", extra={"tags": tags, "error": str(e)})
            raise

    async def increment_usage(self, tool_id: str) -> bool:
        try:
            tool = await self.get_tool(tool_id)
            if tool:
                tool.usage_count += 1
                return await self.update_tool(tool)
            return False
        except Exception as e:
            logger.error("Failed to increment usage", extra={"tool_id": tool_id, "error": str(e)})
            raise
