import asyncio
import sys
sys.path.insert(0, "/Users/subham/Desktop/codes/toolsemantic")

from src.database.redis_client import redis_client
from src.database.vector_store import VectorStore
from src.embeddings.generator import EmbeddingGenerator

async def test_search():
    await redis_client.connect()
    
    vector_store = VectorStore(redis_client)
    embedding_gen = EmbeddingGenerator()
    
    # Check if index exists
    exists = await vector_store.index_exists()
    print(f"Index exists: {exists}")
    
    if exists:
        info = await vector_store.get_index_info()
        print(f"Index info: {info}")
    
    # Generate query embedding
    query = "send message to slack"
    print(f"\nSearching for: {query}")
    query_embedding = await embedding_gen.generate_query_embedding(query)
    print(f"Query embedding generated: {len(query_embedding)} dimensions")
    
    # Try search
    try:
        results = await vector_store.search(query_embedding, k=5)
        print(f"\nFound {len(results)} results:")
        for i, result in enumerate(results, 1):
            print(f"{i}. Tool: {result['tool_id']}, Component: {result['component_type']}, Score: {result['score']:.4f}")
    except Exception as e:
        print(f"Search error: {e}")
        import traceback
        traceback.print_exc()
    
    await redis_client.disconnect()

if __name__ == "__main__":
    asyncio.run(test_search())
