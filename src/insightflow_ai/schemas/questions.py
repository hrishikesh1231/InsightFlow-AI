"""Schemas for natural-language analytics questions."""

from pydantic import BaseModel, Field


class SQLDraftRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class SQLDraftResponse(BaseModel):
    workspace_id: str
    question: str
    sql: str
    explanation: str
    assumptions: list[str]
    model: str
    status: str = "draft"
    execution_enabled: bool = False
    validation_status: str = "not_checked"
    validation_errors: list[str] = Field(default_factory=list)


class SQLExecutionResponse(BaseModel):
    workspace_id: str
    columns: list[str]
    rows: list[dict]
    row_count: int
    truncated: bool
    max_rows: int
    execution_status: str = "completed"


class SQLExecutionRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=20000)
