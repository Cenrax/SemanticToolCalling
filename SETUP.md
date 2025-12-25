# Setup Guide

## Prerequisites

- Python 3.11+
- Docker and Docker Compose
- OpenAI API Key

## Installation Steps

### 1. Set up Python environment

```bash
cd /Users/subham/Desktop/codes/toolsemantic
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

Copy the example environment file and add your OpenAI API key:

```bash
cp .env.example .env
```

Edit `.env` and set:
```
OPENAI_API_KEY=your_actual_openai_api_key_here
```

### 3. Start Redis

```bash
docker-compose up -d redis
```

Verify Redis is running:
```bash
docker ps
```

You should see `toolsemantic-redis` container running.

### 4. Initialize the database

This will create the vector index and load 20 mock tools:

```bash
source venv/bin/activate
python scripts/init_db.py
```

Expected output:
- Vector index created
- 20 tools loaded
- Embeddings generated and indexed
- Total embedding count displayed

### 5. Start the API server

```bash
source venv/bin/activate
uvicorn src.api.main:app --reload
```

The API will be available at: http://localhost:8000

## Testing the System

### 1. Check API health

```bash
curl http://localhost:8000/health
```

### 2. View API documentation

Open in browser: http://localhost:8000/docs

### 3. Search for tools

```bash
curl -X POST http://localhost:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "send a message to slack channel",
    "max_results": 5,
    "min_confidence": 0.7
  }'
```

### 4. Select tools with natural language

```bash
curl "http://localhost:8000/api/v1/tools/select?query=deploy%20my%20application&max_tools=3"
```

### 5. Get statistics

```bash
curl http://localhost:8000/api/v1/stats
```

## Redis Insight

Access Redis Insight UI at: http://localhost:8001

This provides a visual interface to:
- View vector indices
- Inspect tool data
- Monitor cache entries
- Check performance metrics

## Troubleshooting

### Redis connection failed

Check if Redis is running:
```bash
docker-compose ps
docker-compose logs redis
```

Restart Redis:
```bash
docker-compose restart redis
```

### OpenAI API errors

Verify your API key is set correctly in `.env`:
```bash
cat .env | grep OPENAI_API_KEY
```

### Import errors

Reinstall dependencies:
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### Clear cache

```bash
curl -X POST http://localhost:8000/api/v1/cache/clear
```

## Development

### Run tests

```bash
source venv/bin/activate
pytest tests/ -v --cov=src
```

### Format code

```bash
black src/ tests/
ruff check src/ tests/ --fix
```

### View logs

Application logs are in JSON format for easy parsing:
```bash
docker-compose logs -f app
```

## Next Steps

1. Add your OpenAI API key to `.env`
2. Run `python scripts/init_db.py` to initialize
3. Start the API with `uvicorn src.api.main:app --reload`
4. Test semantic search at http://localhost:8000/docs
