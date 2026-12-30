"""FastAPI application entry point for InsightFlow AI."""

from fastapi import FastAPI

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
    """Expose a lightweight health-check endpoint."""
    return {"status": "healthy"}
