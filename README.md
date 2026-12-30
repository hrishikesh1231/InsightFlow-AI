# InsightFlow AI

InsightFlow AI is an agentic analytics platform intended to connect to different public and business datasets, understand their schemas and metrics, and answer natural-language questions with validated SQL, evidence, and visualizations.

## Current implementation status

- FastAPI service and Neon PostgreSQL connectivity check.
- SQLAlchemy business-domain example schema with Alembic migrations.
- Connector registry with a public CSV URL preview adapter.
- The CSV adapter inspects approved HTTPS sources; it does not import rows into PostgreSQL yet.
- BigQuery, file upload, persistent dataset registration, schema profiling, semantic metadata, Text-to-SQL, and chart generation are planned, not implemented.

## Dataset connector API

List implemented connectors: GET /api/v1/connectors

Preview a publicly hosted CSV with POST /api/v1/datasets/preview:

    {
      "name": "Example public dataset",
      "source_url": "https://raw.githubusercontent.com/OWNER/REPOSITORY/BRANCH/path/data.csv",
      "connector_type": "public_csv_url"
    }

This is preview only; no database writes occur. The first adapter accepts HTTPS URLs only from raw.githubusercontent.com, does not follow redirects, limits downloads to 5 MB, and returns at most five sample rows.

## Run locally

    uv sync
    uv run uvicorn insightflow_ai.main:app --reload

Open http://127.0.0.1:8000/docs to try the API.

## Planned connector roadmap

1. Public CSV URL preview (implemented).
2. CSV/Parquet upload and import into isolated PostgreSQL schemas/tables.
3. BigQuery public dataset connector.
4. Dataset registry with discovered schemas, relationships, and provenance.
5. Semantic layer for business metric definitions.
6. Safe Text-to-SQL and agent workflow, followed by evidence-backed charts and reports.

## Engineering and security principles

- Treat dataset content and generated SQL as untrusted input.
- Keep credentials out of source control.
- Enforce database read-only permissions for analytics execution.
- Apply URL allowlists, download limits, query timeouts, row limits, and tenant isolation where applicable.
- Use Alembic migrations for application-owned schema changes.
