"""Pydantic request and response schemas for dataset connections."""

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


class DatasetImportRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    source_url: HttpUrl
    connector_type: str = "public_csv_url"


class DatasetImportResponse(BaseModel):
    id: str
    name: str
    table_name: str
    columns: list[dict[str, str]]
    row_count: int
    imported: bool = True


class ColumnProfile(BaseModel):
    name: str
    database_name: str
    inferred_type: str
    null_count: int
    non_null_count: int
    distinct_count: int
    sample_values: list[str]


class DatasetProfileResponse(BaseModel):
    dataset_id: str
    name: str
    table_name: str
    row_count: int
    columns: list[ColumnProfile]
