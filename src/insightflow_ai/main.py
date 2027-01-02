"""FastAPI application entry point for InsightFlow AI."""

import logging

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from insightflow_ai.connectors.registry import connector_registry
from insightflow_ai.database import get_engine
from insightflow_ai.schemas.questions import SQLDraftRequest, SQLDraftResponse, SQLExecutionRequest, SQLExecutionResponse
from insightflow_ai.schemas.datasets import (
    DatasetImportRequest,
    DatasetImportResponse,
    DatasetPreviewRequest,
    DatasetPreviewResponse,
    DatasetProfileResponse,
    SemanticCatalogResponse,
    DatasetRelationshipsResponse,
    WorkspaceRelationshipsResponse,
    WorkspaceCreateRequest,
    WorkspaceDatasetRequest,
)
from insightflow_ai.services.dataset_import import import_public_csv, list_imported_datasets
from insightflow_ai.services.dataset_management import delete_dataset
from insightflow_ai.services.dataset_profiling import profile_dataset
from insightflow_ai.services.semantic_catalog import generate_semantic_catalog, get_semantic_catalog
from insightflow_ai.services.relationship_discovery import discover_relationships, discover_workspace_relationships
from insightflow_ai.services.workspaces import list_workspaces, create_workspace, get_workspace, add_dataset, remove_dataset
from insightflow_ai.services.gemini_sql import generate_sql_draft
from insightflow_ai.services.sql_validation import validate_sql_draft
from insightflow_ai.services.sql_execution import execute_read_only_query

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
        generate_semantic_catalog(result["id"])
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
    "/api/v1/datasets/{dataset_id}/relationships/discover",
    response_model=DatasetRelationshipsResponse,
    tags=["Relationships"],
)
def run_relationship_discovery(dataset_id: str) -> DatasetRelationshipsResponse:
    """Discover and persist likely relationships to other imported datasets."""
    try:
        return DatasetRelationshipsResponse(**discover_relationships(dataset_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        logger.exception("Relationship discovery failed for dataset_id=%s", dataset_id)
        raise HTTPException(status_code=503, detail="Relationship discovery is unavailable.") from exc




@app.post("/api/v1/workspaces/{workspace_id}/relationships/discover", response_model=WorkspaceRelationshipsResponse, tags=["Relationships"])
def run_workspace_relationship_discovery(workspace_id: str) -> WorkspaceRelationshipsResponse:
    """Discover likely joins only among datasets in the selected workspace."""
    try:
        return WorkspaceRelationshipsResponse(**discover_workspace_relationships(workspace_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        logger.exception("Workspace relationship discovery failed for workspace_id=%s", workspace_id)
        raise HTTPException(status_code=503, detail="Workspace relationship discovery is unavailable.") from exc


@app.post("/api/v1/workspaces/{workspace_id}/sql/draft", response_model=SQLDraftResponse, tags=["AI Analytics"])
async def draft_workspace_sql(workspace_id: str, request: SQLDraftRequest) -> SQLDraftResponse:
    """Generate a SQL draft from workspace metadata. This endpoint never executes SQL."""
    try:
        workspace = get_workspace(workspace_id)
        context_datasets = []
        for dataset in workspace["datasets"]:
            catalog = get_semantic_catalog(dataset["id"])
            context_datasets.append({
                "name": dataset["name"],
                "table_name": dataset["table_name"],
                "row_count": dataset["row_count"],
                "columns": [
                    {
                        "database_name": column["database_name"],
                        "original_name": column["name"],
                        "business_name": column.get("business_name"),
                        "description": column.get("description"),
                        "semantic_type": column.get("semantic_type"),
                        "inferred_type": column.get("inferred_type"),
                    }
                    for column in catalog["columns"]
                ],
            })
        if not context_datasets:
            raise HTTPException(status_code=400, detail="Add at least one dataset to this workspace before asking a question.")
        result = await generate_sql_draft(
            request.question,
            {"workspace_name": workspace["name"], "datasets": context_datasets},
        )
        validation = validate_sql_draft(result["sql"], context_datasets)
        return SQLDraftResponse(
            workspace_id=workspace_id,
            question=request.question,
            validation_status=validation["status"],
            validation_errors=validation["errors"],
            **result,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Gemini SQL drafting failed for workspace_id=%s", workspace_id)
        raise HTTPException(status_code=502, detail="Gemini could not generate a SQL draft. Check API configuration and backend logs.") from exc



@app.post("/api/v1/workspaces/{workspace_id}/sql/execute", response_model=SQLExecutionResponse, tags=["AI Analytics"])
def execute_workspace_sql(workspace_id: str, request: SQLExecutionRequest) -> SQLExecutionResponse:
    """Validate and execute one SQL query using the configured read-only database role."""
    try:
        workspace = get_workspace(workspace_id)
        context_datasets = []
        for dataset in workspace["datasets"]:
            catalog = get_semantic_catalog(dataset["id"])
            context_datasets.append({
                "name": dataset["name"],
                "table_name": dataset["table_name"],
                "row_count": dataset["row_count"],
                "columns": [{"database_name": column["database_name"]} for column in catalog["columns"]],
            })
        if not context_datasets:
            raise HTTPException(status_code=400, detail="This workspace has no datasets.")
        validation = validate_sql_draft(request.sql, context_datasets)
        if validation["status"] != "passed":
            raise HTTPException(status_code=400, detail={"message": "SQL validation failed.", "errors": validation["errors"]})
        result = execute_read_only_query(request.sql)
        return SQLExecutionResponse(workspace_id=workspace_id, **result)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Read-only SQL execution failed for workspace_id=%s", workspace_id)
        raise HTTPException(status_code=500, detail="Query execution failed.") from exc


@app.get("/api/v1/workspaces", tags=["Workspaces"])
def read_workspaces() -> list[dict]:
    try:
        return list_workspaces()
    except SQLAlchemyError as exc:
        logger.exception("Could not list workspaces")
        raise HTTPException(status_code=503, detail="Workspaces are unavailable. Run database migrations.") from exc


@app.post("/api/v1/workspaces", tags=["Workspaces"])
def new_workspace(request: WorkspaceCreateRequest) -> dict:
    try:
        return create_workspace(request.name, request.description)
    except SQLAlchemyError as exc:
        logger.exception("Could not create workspace")
        raise HTTPException(status_code=503, detail="Workspace could not be created. Run database migrations.") from exc


@app.get("/api/v1/workspaces/{workspace_id}", tags=["Workspaces"])
def read_workspace(workspace_id: str) -> dict:
    try:
        return get_workspace(workspace_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Workspace could not be loaded. Run database migrations.") from exc


@app.post("/api/v1/workspaces/{workspace_id}/datasets", tags=["Workspaces"])
def include_dataset(workspace_id: str, request: WorkspaceDatasetRequest) -> dict:
    try:
        return add_dataset(workspace_id, request.dataset_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Dataset could not be added to the workspace.") from exc


@app.delete("/api/v1/workspaces/{workspace_id}/datasets/{dataset_id}", tags=["Workspaces"])
def exclude_dataset(workspace_id: str, dataset_id: str) -> dict:
    try:
        return remove_dataset(workspace_id, dataset_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Dataset could not be removed from the workspace.") from exc
