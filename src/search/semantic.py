from typing import Any

from src.core.config import settings
from src.core.logging import logger
from src.core.models import SearchQuery, SearchResult, Tool
from src.database.cache import QueryCache
from src.database.vector_store import VectorStore
from src.embeddings.generator import EmbeddingGenerator
from src.search.ranker import RelevanceRanker
from src.tools.registry import ToolRegistry


class SemanticSearch:
    def __init__(
        self,
        vector_store: VectorStore,
        embedding_generator: EmbeddingGenerator,
        tool_registry: ToolRegistry,
        query_cache: QueryCache,
        ranker: RelevanceRanker,
    ) -> None:
        self.vector_store = vector_store
        self.embedding_generator = embedding_generator
        self.tool_registry = tool_registry
        self.query_cache = query_cache
        self.ranker = ranker

    async def search(self, query: SearchQuery) -> list[SearchResult]:
        cache_filters = {
            "category": query.category.value if query.category else None,
            "tags": query.tags,
            "max_results": query.max_results,
            "min_confidence": query.min_confidence,
        }
        
        cached_results = await self.query_cache.get(query.query, cache_filters)
        if cached_results:
            logger.info("Returning cached search results", extra={"query": query.query})
            return [SearchResult(**result) for result in cached_results]

        logger.info("Performing semantic search", extra={"query": query.query})

        query_embedding = await self.embedding_generator.generate_query_embedding(query.query)

        k = min(query.max_results * 3, 50)
        
        vector_results = await self.vector_store.search(
            query_embedding=query_embedding,
            k=k,
            category=query.category.value if query.category else None,
            tags=query.tags,
        )

        logger.debug(
            "Vector search complete",
            extra={"query": query.query, "results_count": len(vector_results)},
        )

        tool_scores = await self._aggregate_component_scores(vector_results)

        results = await self._build_search_results(tool_scores, query)

        results = self.ranker.rank_results(results, query)

        results = [r for r in results if r.confidence >= query.min_confidence]
        results = results[: query.max_results]

        await self.query_cache.set(
            query.query,
            [result.model_dump(mode="json") for result in results],
            cache_filters,
        )

        logger.info(
            "Search complete",
            extra={
                "query": query.query,
                "results_count": len(results),
                "avg_confidence": sum(r.confidence for r in results) / len(results) if results else 0,
            },
        )

        return results

    async def _aggregate_component_scores(
        self, vector_results: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        tool_scores: dict[str, dict[str, Any]] = {}

        component_weights = {
            "tool": 0.50,
            "parameter": 0.25,
            "example": 0.15,
            "return": 0.10,
        }

        for result in vector_results:
            tool_id = result["tool_id"]
            component_type = result["component_type"]
            score = 1 - float(result["score"])

            if tool_id not in tool_scores:
                tool_scores[tool_id] = {
                    "total_score": 0.0,
                    "component_scores": {},
                    "matched_components": [],
                }

            weight = component_weights.get(component_type, 0.1)
            weighted_score = score * weight

            if component_type not in tool_scores[tool_id]["component_scores"]:
                tool_scores[tool_id]["component_scores"][component_type] = weighted_score
                tool_scores[tool_id]["matched_components"].append(component_type)
            else:
                current_score = tool_scores[tool_id]["component_scores"][component_type]
                tool_scores[tool_id]["component_scores"][component_type] = max(
                    current_score, weighted_score
                )

        for tool_id in tool_scores:
            tool_scores[tool_id]["total_score"] = sum(
                tool_scores[tool_id]["component_scores"].values()
            )

        return tool_scores

    async def _build_search_results(
        self, tool_scores: dict[str, dict[str, Any]], query: SearchQuery
    ) -> list[SearchResult]:
        results = []

        for tool_id, score_data in tool_scores.items():
            tool = await self.tool_registry.get_tool(tool_id)
            if not tool:
                continue

            if query.category and tool.category != query.category:
                continue

            if query.tags and not any(tag in tool.tags for tag in query.tags):
                continue

            confidence = min(score_data["total_score"], 1.0)

            results.append(
                SearchResult(
                    tool=tool,
                    score=score_data["total_score"],
                    confidence=confidence,
                    matched_components=score_data["matched_components"],
                )
            )

        return results
