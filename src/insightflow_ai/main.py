"""FastAPI application entry point for InsightFlow AI."""

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from insightflow_ai.database import get_engine

app = FastAPI(
    title="InsightFlow AI",
    description="An agentic enterprise intelligence platform.",
    version="0.1.0",
)


@app.get("/", tags=["General"])
def root() -> dict[str, str]:
    """Return basic service information."""
    return {
        "name": "InsightFlow AI",
        "message": "Welcome to InsightFlow AI",
        "status": "running",
    }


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
        raise HTTPException(
            status_code=503,
            detail="Database connection is unavailable.",
        ) from exc
