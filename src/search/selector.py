from src.core.config import settings
from src.core.logging import logger
from src.core.models import SearchQuery, SearchResult, Tool
from src.search.semantic import SemanticSearch


class ToolSelector:
    def __init__(self, semantic_search: SemanticSearch) -> None:
        self.semantic_search = semantic_search
        self.min_confidence = settings.min_confidence_threshold
        self.max_tools = settings.max_tools_returned

    async def select_tools(
        self,
        query: str,
        max_tools: int | None = None,
        min_confidence: float | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
    ) -> list[Tool]:
        search_query = SearchQuery(
            query=query,
            max_results=max_tools or self.max_tools,
            min_confidence=min_confidence or self.min_confidence,
            category=category,
            tags=tags,
        )

        results = await self.semantic_search.search(search_query)

        selected_tools = self._apply_adaptive_selection(results, search_query)

        logger.info(
            "Tools selected",
            extra={
                "query": query,
                "selected_count": len(selected_tools),
                "candidates": len(results),
            },
        )

        return selected_tools

    def _apply_adaptive_selection(
        self, results: list[SearchResult], query: SearchQuery
    ) -> list[Tool]:
        if not results:
            return []

        if len(results) == 1:
            return [results[0].tool]

        scores = [r.score for r in results]
        top_score = scores[0]

        confidence_gap_threshold = 0.15
        selected = [results[0]]

        for i in range(1, len(results)):
            if results[i].score >= query.min_confidence:
                score_gap = selected[-1].score - results[i].score
                
                if score_gap < confidence_gap_threshold:
                    selected.append(results[i])
                else:
                    break

            if len(selected) >= query.max_results:
                break

        return [r.tool for r in selected]

    async def get_tool_recommendations(
        self, query: str, current_tools: list[str]
    ) -> list[Tool]:
        all_results = await self.select_tools(query, max_tools=20, min_confidence=0.5)

        recommendations = [tool for tool in all_results if tool.id not in current_tools]

        return recommendations[:5]
