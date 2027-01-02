# InsightFlow AI

InsightFlow AI is an agentic analytics platform intended to connect to different public and business datasets, understand their schemas and metrics, and answer natural-language questions with validated SQL, evidence, and visualizations.

## Current implementation status

- FastAPI service and Neon PostgreSQL connectivity check.
- SQLAlchemy business-domain example schema with Alembic migrations.
- Connector registry with a public CSV URL adapter.
- Public CSV preview and import endpoints. Imports create uniquely named dataset tables and register dataset metadata.
- React + Vite frontend with a workspace dashboard, dataset list/details, CSV preview/import flow, and a clearly marked placeholder for the future AI question workflow.
- Imported CSV values are currently stored as text. Dataset profiling, dataset deletion, semantic metadata, workspace management, relationship discovery, and initial Gemini SQL drafting are implemented. BigQuery, safe SQL validation/execution, and chart generation are not implemented yet.

## Frontend

The frontend lives in `frontend/`. It uses React, Vite, Tailwind CSS v4, and Lucide icons.

Run the backend in one terminal:

    uv sync
    uv run uvicorn insightflow_ai.main:app --reload

Run the frontend in a second terminal:

    cd frontend
    npm install
    npm run dev

Open the Vite URL shown in the terminal (normally http://localhost:5173). During local development, Vite proxies `/api` and `/health` requests to the FastAPI server at `http://127.0.0.1:8000`. To point the frontend at a separately hosted API, set `VITE_API_BASE_URL` to that API's base URL and configure backend CORS for the frontend origin.

The Ask InsightFlow screen is connected to the Gemini SQL-draft endpoint; generated SQL remains unexecuted until validation and execution safeguards are added. Natural-language question answering is not implemented or connected yet.

## Dataset API

- GET /api/v1/connectors — list implemented connector types.
- POST /api/v1/datasets/preview — inspect a public CSV without storing it.
- POST /api/v1/datasets/import — import a bounded public CSV into Neon.
- GET /api/v1/datasets — list imported dataset metadata.

Example import request:

    {
      "name": "Example public dataset",
      "source_url": "https://raw.githubusercontent.com/OWNER/REPOSITORY/BRANCH/path/data.csv",
      "connector_type": "public_csv_url"
    }

The initial connector accepts HTTPS URLs from a small provider allowlist, does not follow redirects, limits downloads to 5 MB, 100 columns and 20,000 rows. It returns at most five rows for preview. Imported dataset tables receive generated names; source column headers are normalized and mapped in the registry. Each import creates a new table rather than overwriting an existing dataset.

## Backend local run

    uv sync
    uv run uvicorn insightflow_ai.main:app --reload

Open http://127.0.0.1:8000/docs to try the API. Ensure your local .env contains a valid DATABASE_URL before importing; never commit database credentials.

## Planned roadmap

1. Public CSV preview and import (implemented; requires local verification).
2. Add tests, stronger provider-specific URL validation, import management, and schema profiling.
3. BigQuery public dataset connector.
4. Dataset registry enhancements: relationships, data types, and provenance.
5. Semantic layer for business metric definitions.
6. Safe Text-to-SQL and agent workflow, followed by evidence-backed charts and reports.

## Security and engineering principles

- Treat dataset content and generated SQL as untrusted input.
- Keep credentials out of source control.
- Enforce database read-only permissions for analytics execution.
- Apply URL allowlists, download limits, query timeouts, row limits, and tenant isolation where applicable.
- Use Alembic migrations for application-owned schema changes.
