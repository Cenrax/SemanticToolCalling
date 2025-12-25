from src.core.logging import logger
from src.core.models import SearchQuery, SearchResult


class RelevanceRanker:
    def rank_results(self, results: list[SearchResult], query: SearchQuery) -> list[SearchResult]:
        for result in results:
            result.score = self._calculate_final_score(result, query)
            result.confidence = min(result.score, 1.0)

        results.sort(key=lambda r: r.score, reverse=True)

        logger.debug(
            "Results ranked",
            extra={
                "query": query.query,
                "top_score": results[0].score if results else 0,
                "count": len(results),
            },
        )

        return results

    def _calculate_final_score(self, result: SearchResult, query: SearchQuery) -> float:
        base_score = result.score

        popularity_boost = min(result.tool.usage_count / 1000.0, 0.1)

        component_diversity_boost = len(result.matched_components) * 0.02

        category_boost = 0.0
        if query.category and result.tool.category == query.category:
            category_boost = 0.05

        tag_boost = 0.0
        if query.tags:
            matching_tags = set(query.tags) & set(result.tool.tags)
            tag_boost = len(matching_tags) * 0.03

        final_score = (
            base_score + popularity_boost + component_diversity_boost + category_boost + tag_boost
        )

        return min(final_score, 1.0)
