"""API request and response schemas for dataset connections."""

from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class DatasetPreviewRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    source_url: HttpUrl
    connector_type: str = "public_csv_url"


class DatasetPreviewResponse(BaseModel):
    name: str
    connector_type: str
    columns: list[str]
    sample_rows: list[dict[str, Any]]
    row_count_scanned: int
    truncated: bool
    imported: bool = False
