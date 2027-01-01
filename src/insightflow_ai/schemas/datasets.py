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


class ColumnSemanticInput(BaseModel):
    original_name: str = Field(min_length=1, max_length=255)
    business_name: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    semantic_type: Literal[
        "dimension", "measure", "identifier", "timestamp", "category", "attribute", "unknown"
    ] = "unknown"
    synonyms: list[str] = Field(default_factory=list, max_length=20)


class SemanticCatalogRequest(BaseModel):
    business_name: str | None = Field(default=None, max_length=120)
    description: str = Field(min_length=1, max_length=4000)
    columns: list[ColumnSemanticInput] = Field(default_factory=list, max_length=100)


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



class ColumnTypeConversionPreview(BaseModel):
    name: str
    database_name: str
    inferred_type: str
    valid_count: int
    invalid_count: int
    null_count: int


class TypeConversionPreviewResponse(BaseModel):
    dataset_id: str
    name: str
    row_count: int
    columns: list[ColumnTypeConversionPreview]
    safe_to_apply: bool


class TypeConversionApplyResponse(BaseModel):
    dataset_id: str
    raw_table_name: str
    typed_table_name: str
    row_count: int
    column_types: dict[str, str]
    raw_data_preserved: bool
