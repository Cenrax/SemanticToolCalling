import asyncio
import sys
sys.path.insert(0, "/Users/subham/Desktop/codes/toolsemantic")

from src.core.models import SearchQuery
from src.database.redis_client import redis_client
from src.database.vector_store import VectorStore
from src.embeddings.generator import EmbeddingGenerator

async def test_debug():
    await redis_client.connect()
    
    vector_store = VectorStore(redis_client)
    embedding_gen = EmbeddingGenerator()
    
    query = "send message to slack"
    query_embedding = await embedding_gen.generate_query_embedding(query)
    
    # Get raw results
    vector_results = await vector_store.search(query_embedding, k=15)
    
    print(f"Raw vector results ({len(vector_results)}):")
    for i, result in enumerate(vector_results[:10], 1):
        score = result['score']
        inverted_score = 1 - score
        print(f"{i}. Tool: {result['tool_id']}, Component: {result['component_type']}")
        print(f"   Raw score: {score:.4f}, Inverted (1-score): {inverted_score:.4f}")
    
    # Test aggregation
    component_weights = {
        "tool": 0.50,
        "parameter": 0.25,
        "example": 0.15,
        "return": 0.10,
    }
    
    tool_scores = {}
    for result in vector_results:
        tool_id = result["tool_id"]
        component_type = result["component_type"]
        score = 1 - float(result["score"])
        
        if tool_id not in tool_scores:
            tool_scores[tool_id] = {"total_score": 0.0, "components": {}}
        
        weight = component_weights.get(component_type, 0.1)
        weighted_score = score * weight
        
        if component_type not in tool_scores[tool_id]["components"]:
            tool_scores[tool_id]["components"][component_type] = weighted_score
    
    for tool_id in tool_scores:
        tool_scores[tool_id]["total_score"] = sum(tool_scores[tool_id]["components"].values())
    
    print(f"\n\nAggregated scores:")
    sorted_tools = sorted(tool_scores.items(), key=lambda x: x[1]["total_score"], reverse=True)
    for tool_id, data in sorted_tools[:5]:
        print(f"\n{tool_id}: {data['total_score']:.4f}")
        for comp, score in data['components'].items():
            print(f"  - {comp}: {score:.4f}")
    
    await redis_client.disconnect()

if __name__ == "__main__":
    asyncio.run(test_debug())
