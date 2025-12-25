from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.core.config import settings
from src.core.logging import logger
from src.database.redis_client import redis_client


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting application", extra={"environment": settings.environment})
    
    await redis_client.connect()
    
    yield
    
    await redis_client.disconnect()
    logger.info("Application shutdown complete")


app = FastAPI(
    title="Semantic Tool Extraction API",
    description="Semantic tool discovery using Redis vector database",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "environment": settings.environment,
        "redis_host": settings.redis_host,
    }


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "message": "Semantic Tool Extraction API",
        "docs": "/docs",
        "health": "/health",
        "api": "/api/v1",
    }
