"""FastAPI application entry point for InsightFlow AI."""

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from insightflow_ai.connectors.registry import connector_registry
from insightflow_ai.database import get_engine
from insightflow_ai.schemas.datasets import DatasetPreviewRequest, DatasetPreviewResponse

app = FastAPI(title="InsightFlow AI", description="An agentic enterprise intelligence platform.", version="0.1.0")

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

@app.post("/api/v1/datasets/preview", response_model=DatasetPreviewResponse, tags=["Datasets"])
async def preview_public_dataset(request: DatasetPreviewRequest) -> DatasetPreviewResponse:
    """Connect to an approved public CSV URL and inspect a bounded sample."""
    try:
        connector = connector_registry.get(request.connector_type)
        preview = await connector.preview(str(request.source_url))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Could not retrieve or inspect the public dataset.") from exc
    return DatasetPreviewResponse(
        name=request.name,
        connector_type=request.connector_type,
        columns=preview.columns,
        sample_rows=preview.sample_rows,
        row_count_scanned=preview.row_count_scanned,
        truncated=preview.truncated,
    )
