from fastapi import APIRouter, HTTPException, Query
from typing import Any

from src.core.logging import logger
from src.core.models import SearchQuery, SearchResult, Tool, ToolCategory
from src.database.cache import QueryCache
from src.database.redis_client import redis_client
from src.database.vector_store import VectorStore
from src.embeddings.generator import EmbeddingGenerator
from src.search.ranker import RelevanceRanker
from src.search.semantic import SemanticSearch
from src.search.selector import ToolSelector
from src.tools.registry import ToolRegistry

router = APIRouter(prefix="/api/v1", tags=["tools"])

tool_registry = ToolRegistry(redis_client)
vector_store = VectorStore(redis_client)
embedding_generator = EmbeddingGenerator()
query_cache = QueryCache(redis_client)
ranker = RelevanceRanker()
semantic_search = SemanticSearch(
    vector_store, embedding_generator, tool_registry, query_cache, ranker
)
tool_selector = ToolSelector(semantic_search)


@router.post("/search", response_model=list[SearchResult])
async def search_tools(query: SearchQuery) -> list[SearchResult]:
    try:
        results = await semantic_search.search(query)
        return results
    except Exception as e:
        logger.error("Search failed", extra={"error": str(e), "query": query.query})
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@router.get("/tools/select")
async def select_tools(
    query: str = Query(..., description="Natural language query"),
    max_tools: int = Query(10, ge=1, le=50, description="Maximum tools to return"),
    min_confidence: float = Query(0.7, ge=0.0, le=1.0, description="Minimum confidence"),
    category: str | None = Query(None, description="Filter by category"),
    tags: str | None = Query(None, description="Comma-separated tags"),
) -> dict[str, Any]:
    try:
        tag_list = tags.split(",") if tags else None
        
        tools = await tool_selector.select_tools(
            query=query,
            max_tools=max_tools,
            min_confidence=min_confidence,
            category=category,
            tags=tag_list,
        )
        
        return {
            "query": query,
            "selected_count": len(tools),
            "tools": [tool.model_dump(mode="json") for tool in tools],
        }
    except Exception as e:
        logger.error("Tool selection failed", extra={"error": str(e), "query": query})
        raise HTTPException(status_code=500, detail=f"Tool selection failed: {str(e)}")


@router.get("/tools/{tool_id}", response_model=Tool)
async def get_tool(tool_id: str) -> Tool:
    try:
        tool = await tool_registry.get_tool(tool_id)
        if not tool:
            raise HTTPException(status_code=404, detail=f"Tool {tool_id} not found")
        return tool
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get tool", extra={"error": str(e), "tool_id": tool_id})
        raise HTTPException(status_code=500, detail=f"Failed to get tool: {str(e)}")


@router.get("/tools", response_model=list[Tool])
async def list_tools(
    category: str | None = Query(None, description="Filter by category"),
    limit: int = Query(100, ge=1, le=100, description="Maximum tools to return"),
) -> list[Tool]:
    try:
        if category:
            tools = await tool_registry.get_tools_by_category(category)
        else:
            tools = await tool_registry.get_all_tools()
        
        return tools[:limit]
    except Exception as e:
        logger.error("Failed to list tools", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Failed to list tools: {str(e)}")


@router.get("/stats")
async def get_stats() -> dict[str, Any]:
    try:
        all_tools = await tool_registry.get_all_tools()
        index_info = await vector_store.get_index_info()
        cache_stats = await query_cache.get_stats()
        
        category_counts = {}
        for tool in all_tools:
            cat = tool.category.value
            category_counts[cat] = category_counts.get(cat, 0) + 1
        
        return {
            "total_tools": len(all_tools),
            "category_distribution": category_counts,
            "vector_index": index_info,
            "cache": cache_stats,
        }
    except Exception as e:
        logger.error("Failed to get stats", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")


@router.post("/cache/clear")
async def clear_cache() -> dict[str, Any]:
    try:
        cleared = await query_cache.clear_all()
        return {"cleared_entries": cleared, "status": "success"}
    except Exception as e:
        logger.error("Failed to clear cache", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Failed to clear cache: {str(e)}")
