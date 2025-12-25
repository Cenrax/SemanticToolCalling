from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ParameterType(str, Enum):
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"
    ANY = "any"


class ToolCategory(str, Enum):
    DEVELOPMENT = "development"
    COMMUNICATION = "communication"
    PROJECT_MANAGEMENT = "project_management"
    DATABASE = "database"
    CLOUD_SERVICES = "cloud_services"
    DATA_PROCESSING = "data_processing"
    SECURITY_AUTH = "security_auth"
    MONITORING_LOGGING = "monitoring_logging"


class Parameter(BaseModel):
    name: str = Field(description="Parameter name")
    type: ParameterType = Field(description="Parameter type")
    description: str = Field(description="Parameter description")
    required: bool = Field(default=False, description="Whether parameter is required")
    default: Any | None = Field(default=None, description="Default value")
    enum: list[str] | None = Field(default=None, description="Allowed values for enum types")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Parameter name cannot be empty")
        return v.strip()


class ReturnType(BaseModel):
    type: ParameterType = Field(description="Return type")
    description: str = Field(description="Return value description")
    schema: dict[str, Any] | None = Field(default=None, description="Return value schema")


class ToolExample(BaseModel):
    description: str = Field(description="Example description")
    code: str = Field(description="Example code")
    input: dict[str, Any] | None = Field(default=None, description="Example input")
    output: Any | None = Field(default=None, description="Example output")


class Tool(BaseModel):
    id: str = Field(description="Unique tool identifier")
    name: str = Field(description="Tool name")
    description: str = Field(description="Detailed tool description")
    category: ToolCategory = Field(description="Tool category")
    version: str = Field(default="1.0.0", description="Tool version")
    parameters: list[Parameter] = Field(default_factory=list, description="Tool parameters")
    return_type: ReturnType = Field(description="Return type specification")
    examples: list[ToolExample] = Field(default_factory=list, description="Usage examples")
    tags: list[str] = Field(default_factory=list, description="Metadata tags")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Update timestamp")
    usage_count: int = Field(default=0, description="Usage count for popularity")
    average_latency: float | None = Field(default=None, description="Average latency in ms")

    @field_validator("id", "name")
    @classmethod
    def validate_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field cannot be empty")
        return v.strip()

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: str) -> str:
        if not v or len(v.strip()) < 10:
            raise ValueError("Description must be at least 10 characters")
        return v.strip()

    def model_post_init(self, __context: Any) -> None:
        self.updated_at = datetime.utcnow()


class ToolEmbedding(BaseModel):
    tool_id: str = Field(description="Tool identifier")
    component_type: str = Field(description="Component type: tool, parameter, return, example")
    component_id: str | None = Field(default=None, description="Component identifier")
    text: str = Field(description="Text that was embedded")
    embedding: list[float] = Field(description="Vector embedding")
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SearchQuery(BaseModel):
    query: str = Field(description="Natural language search query")
    category: ToolCategory | None = Field(default=None, description="Filter by category")
    tags: list[str] | None = Field(default=None, description="Filter by tags")
    max_results: int = Field(default=10, description="Maximum results to return")
    min_confidence: float = Field(default=0.7, description="Minimum confidence threshold")


class SearchResult(BaseModel):
    tool: Tool = Field(description="Matched tool")
    score: float = Field(description="Relevance score")
    confidence: float = Field(description="Confidence score")
    matched_components: list[str] = Field(
        default_factory=list, description="Components that matched"
    )


class ToolsetMetadata(BaseModel):
    hash: str = Field(description="Deterministic hash of toolset")
    tool_count: int = Field(description="Number of tools")
    version: str = Field(description="Toolset version")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    indexed_at: datetime | None = Field(default=None, description="When indexing completed")
    embedding_count: int = Field(default=0, description="Total embeddings generated")
