class ToolSemanticException(Exception):
    pass


class ToolValidationError(ToolSemanticException):
    pass


class ToolNotFoundError(ToolSemanticException):
    pass


class EmbeddingGenerationError(ToolSemanticException):
    pass


class RedisConnectionError(ToolSemanticException):
    pass


class IndexCreationError(ToolSemanticException):
    pass


class SearchError(ToolSemanticException):
    pass


class CacheError(ToolSemanticException):
    pass
