# System Architecture

## Query Flow Architecture

```mermaid
flowchart TD
    A[User Query] --> B[FastAPI Routes]
    B --> C[Tool Selector]
    C --> D[Semantic Search Engine]
    
    D --> E[Query Cache Check]
    E -->|Cache Miss| F[Embedding Generator]
    E -->|Cache Hit| M[Return Cached Results]
    
    F --> G[OpenAI API]
    G --> H[Vector Store]
    H --> I[Redis Vector DB]
    
    I --> J[Relevance Ranker]
    J --> K[Tool Registry]
    K --> L[Selected Tools]
    
    L --> N[Tool Executor]
    N --> O[Execution Results]
    
    M --> P[API Response]
    O --> P
    
    style A fill:#e1f5fe
    style B fill:#f3e5f5
    style I fill:#fff3e0
    style G fill:#ffebee
    style P fill:#e8f5e8
```

## Detailed Low-Level Design (LLD)

### Class Architecture Diagram

```mermaid
classDiagram
    class FastAPIRoutes {
        +router: APIRouter
        +tool_registry: ToolRegistry
        +semantic_search: SemanticSearch
        +search_tools(query: SearchQuery) SearchResult[]
        +select_tools(query, max_tools, min_confidence) dict
        +get_tool(tool_id: str) Tool
        +list_tools(category, limit) Tool[]
    }

    class SemanticSearch {
        -vector_store: VectorStore
        -embedding_generator: EmbeddingGenerator
        -tool_registry: ToolRegistry
        -query_cache: QueryCache
        -ranker: RelevanceRanker
        +search(query: SearchQuery) SearchResult[]
        -_aggregate_component_scores(vector_results) dict
        -_build_search_results(tool_scores, query) SearchResult[]
    }

    class VectorStore {
        -redis: RedisClient
        -index_name: str
        -vector_field: str
        +create_index() void
        +add_embedding(embedding: ToolEmbedding) bool
        +bulk_add_embeddings(embeddings: ToolEmbedding[]) int
        +search(query_embedding, k, category, tags) dict[]
        +get_tool_embeddings(tool_id: str) dict[]
        +delete_tool_embeddings(tool_id: str) int
        +get_index_info() dict
    }

    class EmbeddingGenerator {
        +generate_query_embedding(query: str) float[]
        +generate_tool_embeddings(tool: Tool) ToolEmbedding[]
        +batch_generate_embeddings(texts: str[]) float[][]
    }

    class ToolRegistry {
        -redis: RedisClient
        +get_tool(tool_id: str) Tool
        +get_all_tools() Tool[]
        +get_tools_by_category(category: str) Tool[]
        +add_tool(tool: Tool) bool
        +update_tool(tool: Tool) bool
        +delete_tool(tool_id: str) bool
    }

    class QueryCache {
        -redis: RedisClient
        +get(query: str, filters: dict) SearchResult[]
        +set(query: str, results: SearchResult[], filters: dict) bool
        +clear_all() int
        +get_stats() dict
    }

    class RelevanceRanker {
        +rank_results(results: SearchResult[], query: SearchQuery) SearchResult[]
        -calculate_popularity_boost(tool: Tool) float
        -apply_category_filter(results, category) SearchResult[]
        -apply_confidence_threshold(results, threshold) SearchResult[]
    }

    class ToolSelector {
        -semantic_search: SemanticSearch
        +select_tools(query, max_tools, min_confidence, category, tags) Tool[]
        -adaptive_selection(results: SearchResult[], max_tools) Tool[]
    }

    class ToolExecutor {
        -execution_history: dict[]
        +execute_tool(tool_id: str, arguments: dict) dict
        +get_execution_history() dict[]
        +clear_history() void
        -_mock_execute(tool_id: str, arguments: dict) dict
    }

    class Tool {
        +id: str
        +name: str
        +description: str
        +category: ToolCategory
        +parameters: Parameter[]
        +return_type: ReturnType
        +examples: ToolExample[]
        +tags: str[]
        +usage_count: int
    }

    class ToolEmbedding {
        +tool_id: str
        +component_type: str
        +component_id: str
        +text: str
        +embedding: float[]
        +created_at: datetime
    }

    FastAPIRoutes --> SemanticSearch
    FastAPIRoutes --> ToolRegistry
    SemanticSearch --> VectorStore
    SemanticSearch --> EmbeddingGenerator
    SemanticSearch --> ToolRegistry
    SemanticSearch --> QueryCache
    SemanticSearch --> RelevanceRanker
    ToolSelector --> SemanticSearch
    VectorStore --> ToolEmbedding
    ToolRegistry --> Tool
    EmbeddingGenerator --> ToolEmbedding
```

## Detailed Component Specifications

### FastAPIRoutes Class
**Purpose**: HTTP API layer handling incoming requests
- `search_tools(query: SearchQuery)`: Main search endpoint
- `select_tools(query, max_tools, min_confidence)`: Tool selection with filtering
- `get_tool(tool_id: str)`: Retrieve specific tool details
- `list_tools(category, limit)`: List tools with optional category filter

### SemanticSearch Class
**Purpose**: Core search orchestration with multi-component matching
- `search(query: SearchQuery)`: Main search method with caching
- `_aggregate_component_scores()`: Weighted scoring (Tool 50%, Parameter 25%, Example 15%, Return 10%)
- `_build_search_results()`: Build SearchResult objects from scored tools

### VectorStore Class
**Purpose**: Redis vector database operations
- `create_index()`: Creates HNSW index with COSINE similarity
- `add_embedding()`: Index individual tool component embeddings
- `search()`: Vector similarity search with metadata filtering
- Index configuration: M=16, EF_CONSTRUCTION=200, 1536 dimensions

### EmbeddingGenerator Class
**Purpose**: OpenAI API integration for vector embeddings
- `generate_query_embedding()`: Convert query to 1536-dim vector
- `generate_tool_embeddings()`: Decompose tool into 4 component embeddings
- `batch_generate_embeddings()`: Efficient batch processing

### ToolRegistry Class
**Purpose**: Tool metadata management and CRUD operations
- `get_tool()`: Retrieve tool by ID from Redis
- `get_all_tools()`: List all registered tools
- `get_tools_by_category()`: Filter tools by category
- Storage format: JSON with tool metadata and usage statistics

### QueryCache Class
**Purpose**: Redis-based result caching for performance
- `get()`: Retrieve cached search results
- `set()`: Cache results with 1-hour TTL
- Cache key format: `cache:query:{hash}` with filter metadata

### RelevanceRanker Class
**Purpose**: Multi-factor relevance scoring and ranking
- `rank_results()`: Apply popularity boosting and confidence scoring
- `calculate_popularity_boost()`: Boost frequently used tools
- `apply_confidence_threshold()`: Filter low-confidence results

### ToolSelector Class
**Purpose**: Intelligent tool selection orchestration
- `select_tools()`: Main selection interface
- `adaptive_selection()`: Dynamic tool count based on score distribution

### ToolExecutor Class
**Purpose**: Mock tool execution for testing
- `execute_tool()`: Execute tool with provided arguments
- `_mock_execute()`: Return predefined mock responses
- Tracks execution history with timestamps and status

## Data Flow Specifications

### Search Request Flow
1. **HTTP Request** → FastAPIRoutes.select_tools()
2. **Query Processing** → SemanticSearch.search()
3. **Cache Check** → QueryCache.get() (TTL: 1 hour)
4. **Embedding Generation** → EmbeddingGenerator.generate_query_embedding()
5. **Vector Search** → VectorStore.search() (KNN, HNSW index)
6. **Score Aggregation** → SemanticSearch._aggregate_component_scores()
7. **Result Building** → SemanticSearch._build_search_results()
8. **Ranking** → RelevanceRanker.rank_results()
9. **Cache Storage** → QueryCache.set()
10. **Response** → Formatted JSON with selected tools

### Component Embedding Strategy
- **Tool Description**: Primary semantic matching (50% weight)
- **Parameters**: Parameter names and descriptions (25% weight)
- **Examples**: Usage examples and code snippets (15% weight)
- **Return Types**: Return value descriptions (10% weight)

### Redis Data Structure
```
tool:embedding:{tool_id}:{component_type}[:{component_id}]
├── tool_id: str
├── component_type: str (tool/parameter/example/return)
├── text: str
├── embedding: float[1536]
├── category: str
├── tags: str[]
└── usage_count: int

tool:registry:{tool_id}
├── id: str
├── name: str
├── description: str
├── category: str
├── parameters: Parameter[]
├── examples: ToolExample[]
├── usage_count: int
└── created_at: datetime

cache:query:{hash}
├── query: str
├── results: SearchResult[]
├── filters: dict
└── expires_at: datetime
```

## API Endpoints Specification

### Core Search Endpoints
- `POST /api/v1/search` - Semantic tool search
- `GET /api/v1/tools/select` - Tool selection with filtering
- `GET /api/v1/tools/{tool_id}` - Get tool details
- `GET /api/v1/tools` - List all tools

### Utility Endpoints
- `GET /api/v1/stats` - System statistics
- `POST /api/v1/cache/clear` - Clear cache
- `GET /health` - Health check
- `GET /docs` - OpenAPI documentation

### Request/Response Models
```python
SearchQuery:
  query: str (required)
  category: ToolCategory (optional)
  tags: str[] (optional)
  max_results: int (default: 10)
  min_confidence: float (default: 0.7)

SearchResult:
  tool: Tool
  score: float (0.0-1.0)
  confidence: float (0.0-1.0)
  matched_components: str[]
```

## Performance Characteristics

### Latency Targets
- **Cached Queries**: <50ms (Redis cache hit)
- **New Queries**: <500ms (including OpenAI API)
- **Vector Search**: ~100ms (HNSW index lookup)
- **Embedding Generation**: ~200ms (OpenAI API)

### Scalability Features
- **Batch Processing**: Efficient OpenAI API usage
- **HNSW Index**: O(log n) vector search complexity
- **Redis Clustering**: Horizontal scaling support
- **Connection Pooling**: Optimized Redis connections

### Monitoring Metrics
- Query latency distribution (p50, p95, p99)
- Cache hit/miss ratios
- Vector search result quality
- Tool usage statistics and popularity trends
