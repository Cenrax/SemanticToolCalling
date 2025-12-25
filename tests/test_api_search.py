import asyncio
import sys
sys.path.insert(0, "/Users/subham/Desktop/codes/toolsemantic")

from src.core.models import SearchQuery
from src.database.redis_client import redis_client
from src.database.vector_store import VectorStore
from src.database.cache import QueryCache
from src.embeddings.generator import EmbeddingGenerator
from src.search.ranker import RelevanceRanker
from src.search.semantic import SemanticSearch
from src.tools.registry import ToolRegistry

async def test_full_search():
    await redis_client.connect()
    
    tool_registry = ToolRegistry(redis_client)
    vector_store = VectorStore(redis_client)
    embedding_generator = EmbeddingGenerator()
    query_cache = QueryCache(redis_client)
    ranker = RelevanceRanker()
    
    semantic_search = SemanticSearch(
        vector_store, embedding_generator, tool_registry, query_cache, ranker
    )
    
    query = SearchQuery(
        query="send message to slack",
        max_results=5,
        min_confidence=0.7
    )
    
    print(f"Testing search for: {query.query}")
    print(f"Max results: {query.max_results}, Min confidence: {query.min_confidence}")
    
    try:
        results = await semantic_search.search(query)
        print(f"\nFound {len(results)} results:")
        for i, result in enumerate(results, 1):
            print(f"\n{i}. {result.tool.name}")
            print(f"   ID: {result.tool.id}")
            print(f"   Score: {result.score:.4f}")
            print(f"   Confidence: {result.confidence:.4f}")
            print(f"   Matched: {result.matched_components}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    
    await redis_client.disconnect()

if __name__ == "__main__":
    asyncio.run(test_full_search())
