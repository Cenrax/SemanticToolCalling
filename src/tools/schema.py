from typing import Any

from src.core.exceptions import ToolValidationError
from src.core.logging import logger
from src.core.models import Tool


class ToolValidator:
    @staticmethod
    def validate_tool(tool: Tool) -> bool:
        try:
            if not tool.id or not tool.name:
                raise ToolValidationError("Tool must have id and name")

            if len(tool.description) < 10:
                raise ToolValidationError("Tool description must be at least 10 characters")

            for param in tool.parameters:
                if not param.name:
                    raise ToolValidationError(f"Parameter in tool {tool.id} must have a name")
                if not param.description:
                    raise ToolValidationError(
                        f"Parameter {param.name} in tool {tool.id} must have a description"
                    )

            if not tool.return_type.description:
                raise ToolValidationError(f"Tool {tool.id} must have return type description")

            logger.debug("Tool validation passed", extra={"tool_id": tool.id})
            return True

        except Exception as e:
            logger.error("Tool validation failed", extra={"tool_id": tool.id, "error": str(e)})
            raise

    @staticmethod
    def validate_tools(tools: list[Tool]) -> tuple[bool, list[str]]:
        errors: list[str] = []
        tool_ids = set()

        for tool in tools:
            if tool.id in tool_ids:
                errors.append(f"Duplicate tool ID: {tool.id}")
            tool_ids.add(tool.id)

            try:
                ToolValidator.validate_tool(tool)
            except ToolValidationError as e:
                errors.append(f"Tool {tool.id}: {str(e)}")

        if errors:
            logger.error("Toolset validation failed", extra={"error_count": len(errors)})
            return False, errors

        logger.info("Toolset validation passed", extra={"tool_count": len(tools)})
        return True, []
