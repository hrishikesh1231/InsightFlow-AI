"""Pydantic request and response schemas for dataset connections."""

from typing import Any, Literal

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


class SemanticColumnResponse(ColumnProfile):
    business_name: str | None = None
    description: str | None = None
    semantic_type: str = "unknown"
    synonyms: list[str] = Field(default_factory=list)


class SemanticCatalogResponse(BaseModel):
    dataset_id: str
    name: str
    business_name: str | None = None
    description: str | None = None
    columns: list[SemanticColumnResponse]


class DatasetRelationshipResponse(BaseModel):
    source_dataset_id: str
    source_dataset_name: str
    source_column: str
    target_dataset_id: str
    target_dataset_name: str
    target_column: str
    confidence: float
    overlap_ratio: float
    target_uniqueness: float
    matched_values: int
    evidence: str


class DatasetRelationshipsResponse(BaseModel):
    dataset_id: str
    relationships: list[DatasetRelationshipResponse]
    scanned_datasets: int


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class WorkspaceDatasetRequest(BaseModel):
    dataset_id: str = Field(min_length=1, max_length=32)


class WorkspaceRelationshipsResponse(BaseModel):
    workspace_id: str
    workspace_name: str
    relationships: list[DatasetRelationshipResponse]
    scanned_datasets: int
    message: str | None = None
