"""FastAPI application entry point for InsightFlow AI."""

import logging

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from insightflow_ai.connectors.registry import connector_registry
from insightflow_ai.database import get_engine
from insightflow_ai.schemas.datasets import (
    DatasetImportRequest,
    DatasetImportResponse,
    DatasetPreviewRequest,
    DatasetPreviewResponse,
    DatasetProfileResponse,
    SemanticCatalogRequest,
    SemanticCatalogResponse,
    TypeConversionPreviewResponse,
    TypeConversionApplyResponse,
)
from insightflow_ai.services.dataset_import import import_public_csv, list_imported_datasets
from insightflow_ai.services.dataset_management import delete_dataset
from insightflow_ai.services.dataset_profiling import profile_dataset
from insightflow_ai.services.semantic_catalog import get_semantic_catalog, save_semantic_catalog
from insightflow_ai.services.dataset_types import preview_type_conversion, apply_type_conversion

logger = logging.getLogger(__name__)

app = FastAPI(
    title="InsightFlow AI",
    description="An agentic enterprise intelligence platform.",
    version="0.1.0",
)


@app.get("/", tags=["General"])
def root() -> dict[str, str]:
    """Return basic service information."""
    return {"name": "InsightFlow AI", "message": "Welcome to InsightFlow AI", "status": "running"}


@app.get("/health", tags=["General"])
def health_check() -> dict[str, str]:
    """Expose a lightweight application health check."""
    return {"status": "healthy"}


@app.get("/health/db", tags=["General"])
def database_health_check() -> dict[str, str]:
    """Check whether the application can execute a simple database query."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database connection is unavailable.") from exc


@app.get("/api/v1/connectors", tags=["Datasets"])
def list_connectors() -> dict[str, list[str]]:
    """List connector types currently implemented by the application."""
    return {"connectors": connector_registry.list_types()}


@app.post(
    "/api/v1/datasets/preview",
    response_model=DatasetPreviewResponse,
    tags=["Datasets"],
)
async def preview_public_dataset(request: DatasetPreviewRequest) -> DatasetPreviewResponse:
    """Preview a public CSV without writing it to the database."""
    try:
        connector = connector_registry.get(request.connector_type)
        preview = await connector.preview(str(request.source_url))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not retrieve or inspect the public dataset.",
        ) from exc

    return DatasetPreviewResponse(
        name=request.name,
        connector_type=request.connector_type,
        columns=preview.columns,
        sample_rows=preview.sample_rows,
        row_count_scanned=preview.row_count_scanned,
        truncated=preview.truncated,
    )


@app.post(
    "/api/v1/datasets/import",
    response_model=DatasetImportResponse,
    tags=["Datasets"],
)
async def import_dataset(request: DatasetImportRequest) -> DatasetImportResponse:
    """Download a bounded public CSV and persist it as an isolated dataset table."""
    if request.connector_type != "public_csv_url":
        raise HTTPException(status_code=400, detail="Unsupported connector type.")

    try:
        connector = connector_registry.get(request.connector_type)
        columns, rows = await connector.load(str(request.source_url))
        result = import_public_csv(request.name, str(request.source_url), columns, rows)
        return DatasetImportResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Dataset could not be saved to the database.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not retrieve or import the public dataset.",
        ) from exc


@app.get("/api/v1/datasets", tags=["Datasets"])
def get_imported_datasets() -> list[dict]:
    """List imported datasets and their registered metadata."""
    try:
        return list_imported_datasets()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Dataset registry is unavailable.") from exc


@app.delete("/api/v1/datasets/{dataset_id}", tags=["Datasets"])
def remove_dataset(dataset_id: str) -> dict:
    """Permanently delete an imported dataset and its associated metadata."""
    try:
        return delete_dataset(dataset_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to delete dataset_id=%s", dataset_id)
        raise HTTPException(status_code=503, detail="Dataset could not be deleted. Check the backend terminal logs for the database error.") from exc


@app.get(
    "/api/v1/datasets/{dataset_id}/profile",
    response_model=DatasetProfileResponse,
    tags=["Datasets"],
)
def get_dataset_profile(dataset_id: str) -> DatasetProfileResponse:
    """Inspect an imported dataset's columns, types, nulls, and cardinality."""
    try:
        return DatasetProfileResponse(**profile_dataset(dataset_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Dataset profile is unavailable.") from exc



@app.get(
    "/api/v1/datasets/{dataset_id}/type-conversion/preview",
    response_model=TypeConversionPreviewResponse,
    tags=["Data Types"],
)
def get_type_conversion_preview(dataset_id: str) -> TypeConversionPreviewResponse:
    """Preview inferred types and count values that cannot be converted."""
    try:
        return TypeConversionPreviewResponse(**preview_type_conversion(dataset_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Type conversion preview is unavailable.") from exc


@app.post(
    "/api/v1/datasets/{dataset_id}/type-conversion/apply",
    response_model=TypeConversionApplyResponse,
    tags=["Data Types"],
)
def convert_dataset_types(dataset_id: str) -> TypeConversionApplyResponse:
    """Create a typed analytics copy while preserving the raw imported table."""
    try:
        return TypeConversionApplyResponse(**apply_type_conversion(dataset_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to create typed copy for dataset_id=%s", dataset_id)
        raise HTTPException(status_code=503, detail="Typed dataset could not be created. Check backend logs.") from exc


@app.get(
    "/api/v1/datasets/{dataset_id}/semantic-catalog",
    response_model=SemanticCatalogResponse,
    tags=["Semantic Catalog"],
)
def read_semantic_catalog(dataset_id: str) -> SemanticCatalogResponse:
    """Read physical profiling data enriched with business definitions."""
    try:
        return SemanticCatalogResponse(**get_semantic_catalog(dataset_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Semantic catalog is unavailable.") from exc


@app.post(
    "/api/v1/datasets/{dataset_id}/semantic-catalog",
    response_model=SemanticCatalogResponse,
    tags=["Semantic Catalog"],
)
def write_semantic_catalog(
    dataset_id: str, request: SemanticCatalogRequest
) -> SemanticCatalogResponse:
    """Save user-provided business meaning for a dataset and its columns."""
    try:
        return SemanticCatalogResponse(
            **save_semantic_catalog(dataset_id, request.model_dump())
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Semantic catalog could not be saved.") from exc
