from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    redis_host: str = Field(default="localhost", description="Redis host")
    redis_port: int = Field(default=6379, description="Redis port")
    redis_password: str = Field(default="", description="Redis password")
    redis_db: int = Field(default=0, description="Redis database number")
    redis_max_connections: int = Field(default=50, description="Redis connection pool size")

    openai_api_key: str = Field(description="OpenAI API key")
    openai_org_id: str | None = Field(default=None, description="OpenAI organization ID")

    log_level: str = Field(default="INFO", description="Logging level")
    environment: str = Field(default="development", description="Environment name")

    vector_dimensions: int = Field(default=1536, description="Vector embedding dimensions")
    hnsw_m: int = Field(default=16, description="HNSW M parameter")
    hnsw_ef_construction: int = Field(default=200, description="HNSW EF_CONSTRUCTION parameter")

    cache_ttl: int = Field(default=3600, description="Cache TTL in seconds")
    cache_max_size: int = Field(default=1000, description="Maximum cache size")

    embedding_model: str = Field(
        default="text-embedding-3-small", description="OpenAI embedding model"
    )
    embedding_batch_size: int = Field(default=2048, description="Embedding batch size")
    embedding_max_retries: int = Field(default=3, description="Max retries for embedding API")

    min_confidence_threshold: float = Field(default=0.5, ge=0.0, le=1.0, description="Minimum confidence for tool selection")
    max_tools_returned: int = Field(default=10, ge=1, le=50, description="Maximum tools to return")

    @property
    def redis_url(self) -> str:
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"


settings = Settings()
