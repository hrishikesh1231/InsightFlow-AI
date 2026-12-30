# InsightFlow AI

An agentic enterprise intelligence platform that helps business users ask questions about their data in natural language and receive evidence-backed answers.

## Current status

The initial FastAPI service is being built. The first endpoints are:

- `GET /` — basic service information
- `GET /health` — service health check
- `GET /docs` — interactive OpenAPI documentation (provided by FastAPI)

## Technology foundations

- Python 3.12
- uv for project and dependency management
- FastAPI for the HTTP API
- Uvicorn as the ASGI server
- Pydantic Settings for configuration (to be introduced when needed)

## Run locally

From the repository root:

```powershell
uv sync
uv run uvicorn insightflow_ai.main:app --reload
```

Open:

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/docs

## Engineering approach

We will build this incrementally: database foundation, schema and metric metadata, retrieval, safe text-to-SQL, agent orchestration, result verification, and finally the user interface and deployment. Each component will be introduced with tests and an explanation of its design trade-offs.
