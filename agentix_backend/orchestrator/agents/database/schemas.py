from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class ToolExecutionResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)

    success: bool
    operation: str
    message: str
    data: dict[str, JsonValue] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    pending_approval: dict[str, JsonValue] | None = None


class DatabaseAgentResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)

    answer: str
    success: bool = True
    tool_names: list[str] = Field(default_factory=list)
    execution_results: list[ToolExecutionResult] = Field(default_factory=list)
    pending_approval: dict[str, JsonValue] | None = None


class PaginationInput(BaseModel):
    model_config = ConfigDict(extra='forbid')

    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
