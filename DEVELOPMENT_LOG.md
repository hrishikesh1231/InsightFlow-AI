# InsightFlow AI — Development Log

> Purpose: maintain a chronological, honest record of the project's implementation, technical decisions, tests, problems, and learning outcomes. Update this file at the end of every meaningful development session.

## Project overview

**InsightFlow AI** is an agentic enterprise intelligence platform. It aims to let business users ask questions about company data in natural language and receive answers supported by validated, read-only SQL results, explanations, and visualizations.

The project is being developed as both a working engineering portfolio project and a structured learning exercise. Every major component should be understood well enough to explain and defend in a software engineering interview.

## Current technology direction

| Area | Technology | Intended responsibility |
|---|---|---|
| Language | Python 3.12 | Backend and AI workflows |
| Package management | uv | Environments, dependencies, lockfile |
| API | FastAPI | HTTP endpoints |
| ASGI server | Uvicorn | Run the API |
| Settings | Pydantic Settings | Typed application configuration |
| Database | Neon PostgreSQL | Relational application and analytics data |
| ORM / SQL access | SQLAlchemy | Database connectivity and persistence |
| Retrieval | pgvector + embeddings | Retrieve relevant schema and business definitions |
| LLM | OpenAI API | Natural-language understanding and generation |
| Agent orchestration | LangGraph | Stateful, controlled agent workflow |
| SQL parsing | SQLGlot | Parse and inspect generated SQL |
| Frontend (planned) | React + Vite | Chat and analytics dashboard |
| Visualization (planned) | Recharts | Charts and data presentation |
| Deployment (planned) | Docker, GitHub Actions, hosting provider | Packaging and delivery |

Technology choices are provisional until implemented and evaluated. Do not claim a component is implemented merely because it appears in this plan.

## Architecture direction

Target request flow:

1. User submits a business question.
2. The system identifies the relevant data sources, schema, relationships, and metric definitions.
3. Retrieval supplies relevant context to the generation workflow.
4. An LLM proposes SQL using that context.
5. Deterministic validation checks the SQL and enforces query restrictions.
6. A restricted database role executes approved read-only queries with resource limits.
7. Result verification checks whether the returned data supports the proposed answer.
8. The system produces an evidence-backed explanation and, where useful, a chart.

Security principles:
- Never trust an LLM-generated query solely because the model says it is safe.
- Enforce read-only permissions in the database, not only in prompts.
- Apply tenant isolation, query timeouts, row limits, and appropriate access controls.
- Keep secrets in environment variables or a secret manager; never commit API keys or passwords.
- Log useful operational metadata, but do not log credentials or unnecessary sensitive customer data.

---

## Development history

### 2026-12-30 — Repository inspection and initial API foundation

**Repository:** `hrishikesh1231/InsightFlow-AI`  
**Branch:** `main`

**Repository state found**
- Existing `pyproject.toml` configured the project as `insightflow-ai`.
- Python requirement was already set to `>=3.12`.
- `.python-version` contained `3.12`.
- `uv.lock` already existed.
- Existing dependencies included FastAPI, Uvicorn (standard extras), and Pydantic Settings.
- Existing package layout used the `src/` layout: `src/insightflow_ai/`.
- The package already contained `__init__.py`; the README was empty.

**Changes made**
- Added `src/insightflow_ai/main.py`.
  - Created the FastAPI application object named `app`.
  - Added `GET /` returning basic service information.
  - Added `GET /health` returning a basic health status.
  - Set API title, description, and version metadata.
- Populated this README with project overview, current status, technology direction, and local run instructions.

**Important decisions**
- Kept the existing `src/insightflow_ai` package layout instead of creating a competing `app/` package.
- Kept the existing uv and dependency setup instead of reinitializing the project.
- Introduced only the first API entry point; database and AI dependencies will be added when their implementation begins.

**Verification status**
- GitHub file contents were checked after the changes.
- The application has **not yet been run locally or covered by automated tests** as part of this session.
- Local verification instructions:
  ```powershell
  uv sync
  uv run uvicorn insightflow_ai.main:app --reload
  ```
- Manually check `http://127.0.0.1:8000/`, `http://127.0.0.1:8000/health`, and `http://127.0.0.1:8000/docs`.

**Learning / interview topics**
- Difference between FastAPI (application/framework) and Uvicorn (ASGI server).
- Meaning of ASGI.
- How FastAPI route decorators map HTTP methods and paths to Python functions.
- How the `src/` package layout affects the import path used by Uvicorn.

**Next step**
- Confirm the API runs locally.
- Add the database foundation: Neon PostgreSQL connection, SQLAlchemy engine/session lifecycle, typed settings, and a small tested database health check.
- Explain relational database concepts, connection pooling, ORM vs raw SQL, and transactions before relying on them.


### 2026-12-30 — Local API startup verified

**Goal**
- Run the initial FastAPI application locally and confirm that its starter endpoints are reachable.

**Verification performed by the developer**
- Started the development server from `E:\InsightFlow AI` with:
  ```powershell
  uv run uvicorn insightflow_ai.main:app --reload
  ```
- Uvicorn reported that the server was running at `http://127.0.0.1:8000` and that application startup completed.
- Browser requests returned:
  - `GET /` — `200 OK`
  - `GET /health` — `200 OK`
  - `GET /docs` — `200 OK`
  - `GET /openapi.json` — `200 OK`
- `GET /favicon.ico` returned `404 Not Found`. This is expected for now because no favicon route or static asset has been configured; it does not affect API functionality.

**Verification status**
- The developer successfully started the local API and manually reached the root, health, and Swagger documentation endpoints.
- This confirms basic local startup and route availability only.
- Database connectivity, automated tests, and production readiness have not yet been verified.

**Concepts reinforced**
- HTTP `200 OK` indicates that the request was successfully handled.
- FastAPI exposes interactive Swagger documentation at `/docs` and an OpenAPI schema at `/openapi.json`.
- Uvicorn's `--reload` option watches source files and restarts the development server when code changes.

**Next step**
- Add safe environment configuration and connect the application to Neon PostgreSQL using SQLAlchemy.
- Add a database health check and tests; do not treat the API's current `/health` response as proof that the database is healthy.


### 2026-12-30 — Neon and SQLAlchemy connection foundation added

**Goal**
- Prepare the backend to connect to the Neon PostgreSQL database using SQLAlchemy.

**Changes made**
- Added SQLAlchemy 2.x and Psycopg 3 (binary distribution) to project dependencies in `pyproject.toml`.
- Added `src/insightflow_ai/config.py`:
  - Defines typed application settings with Pydantic Settings.
  - Loads `DATABASE_URL` from the environment and local `.env`.
  - Caches the settings instance.
- Added `src/insightflow_ai/database.py`:
  - Creates and caches a SQLAlchemy engine.
  - Enables `pool_pre_ping` to check pooled connections before use.
  - Defines a session factory and a generator dependency that closes each session.
- Added a safe `.env.example` template. Real credentials must remain in the ignored local `.env` file.
- Added `GET /health/db` to execute `SELECT 1` and report database connectivity. It returns HTTP 503 with a generic message if a SQLAlchemy database operation fails.
- The repository's `.gitignore` excludes local environment files.

**Technical decisions**
- Use Psycopg 3 as the PostgreSQL driver and SQLAlchemy 2.x for connection/session management.
- Keep settings, database infrastructure, and HTTP routes in separate modules.
- Use a pooled Neon connection string for the API.
- Do not expose connection strings or low-level database errors in HTTP responses.

**Verification status**
- Changes were committed to GitHub.
- The developer has created a local `.env` file, but has not yet reported running `uv sync` with the new dependencies or calling `/health/db`.
- Database connectivity is therefore **not yet verified**. Do not describe Neon as connected until the endpoint returns HTTP 200.
- The actual local `.env` file is intentionally not committed.

**Next steps**
- Pull the latest `main` branch.
- Run `uv sync` to install SQLAlchemy and Psycopg and refresh the lockfile.
- Restart the API and call `/health/db`.
- If the connection fails, inspect the local connection URL format and Neon credentials without sharing the secret.


### 2026-12-30 — Neon database connectivity verified

**Verification performed by the developer**
- Pulled the latest repository changes and ran the dependency sync/startup workflow.
- Called `GET /health/db` on the local API.
- Received:
  ```json
  {
    "status": "healthy",
    "database": "connected"
  }
  ```

**Result**
- The application successfully established a connection to Neon PostgreSQL and executed the health-check query (`SELECT 1`).
- This verifies basic database connectivity from the local development environment.
- It does not yet verify ORM model persistence, schema migrations, application-level transactions, or production deployment connectivity.

**Next step**
- Define the first relational business-data schema and implement it with SQLAlchemy models.
- Add controlled schema creation/migrations and tests before using the data for Text-to-SQL.


### 2026-12-30 — Initial commerce schema and Alembic migration added

**Goal**
- Define a relational sample dataset that will later support schema retrieval and natural-language Text-to-SQL.

**Changes made**
- Added SQLAlchemy 2.x typed ORM models in `src/insightflow_ai/models.py`:
  - `Customer`: unique email and city index.
  - `Product`: unique SKU, non-negative price constraint, and category index.
  - `Order`: customer foreign key, allowed-status check constraint, and order-date index.
  - `OrderItem`: order/product foreign keys, positive-quantity and non-negative-price constraints, and unique order/product pair.
- Added Alembic as a dependency.
- Added `alembic.ini`, migration environment, revision template, and initial migration under `migrations/`.
- The initial migration creates the four business tables and their constraints/indexes.
- Kept the SQLAlchemy engine/session setup separate from the ORM model definitions.

**Technical decisions**
- Use `Numeric(12, 2)` for monetary values rather than floating-point types.
- Store `unit_price` on each order item as a purchase-time snapshot so historical order values are not changed by later product price updates.
- Use database constraints and foreign keys to protect data integrity.
- Use Alembic migrations to version schema changes; do not use `Base.metadata.create_all()` as the schema deployment strategy.

**Verification status**
- Source files and migration were committed to GitHub.
- The developer has not yet pulled these changes, installed Alembic, or applied the migration to Neon.
- Table creation and migration execution are therefore **not yet verified**.

**Next steps**
- Pull `main` and run `uv sync`.
- Apply the initial migration with `uv run alembic upgrade head`.
- Inspect the four tables in Neon.
- Add seed data and database tests only after the migration succeeds.


### 2026-12-30 — Deterministic commerce sample-data seeder added

**Goal**
- Populate the migrated commerce schema with a small dataset for future SQL and Text-to-SQL exercises.

**Changes made**
- Added `src/insightflow_ai/seed.py` with five customers, six products, eight orders, and fourteen order items.
- Uses `Decimal` for monetary values and timezone-aware UTC order timestamps.
- Uses ORM relationships to associate orders with customers and order items with products.
- Wraps the operation in a transaction using the SQLAlchemy session factory.
- Includes a safety guard: if any of the four business tables already contain rows, the script skips rather than mixing or duplicating sample records.

**Verification status**
- The seeder has been committed to GitHub.
- It has not yet been run by the developer, so the Neon row counts remain unverified.
- The script intentionally does not delete or overwrite existing business data.

**Next step**
- Pull the latest code, run `uv run python -m insightflow_ai.seed`, and verify the reported counts in Neon.

---

## Ongoing session log template

Copy this section for each meaningful development session and fill it in. Keep entries chronological (newest first or append consistently; this file currently uses chronological append).

### YYYY-MM-DD — Short session title

**Goal**
- What problem or capability was being implemented?

**Concepts learned**
- What concepts were explained and understood?

**Changes made**
- Files created or modified.
- Important functions, classes, endpoints, migrations, or workflows added.

**Technical decisions and trade-offs**
- What was chosen, why, and what alternatives were considered?

**Tests and verification**
- Commands/tests run and their actual results.
- Clearly identify anything not yet tested.

**Issues and resolutions**
- Errors encountered and how they were diagnosed or fixed.

**Interview preparation**
- Questions practiced and concise explanations the developer can give.

**Next steps**
- Small, concrete tasks for the next session.


### 2026-12-30 — Multi-dataset connector foundation added

**Goal**
- Begin moving InsightFlow AI from a fixed sample commerce schema toward a platform that can connect to different public datasets.

**Changes made**
- Added a connector contract and registry under `src/insightflow_ai/connectors/`.
- Added a public CSV URL preview adapter and Pydantic request/response schemas.
- Added `GET /api/v1/connectors` and `POST /api/v1/datasets/preview` endpoints.
- Added HTTPX as the asynchronous HTTP client dependency.
- Updated README to distinguish implemented and planned capabilities.

**Safety and scope**
- The CSV adapter permits HTTPS URLs only from `raw.githubusercontent.com`, rejects credentials/custom ports, does not follow redirects, limits downloads to 5 MB, and returns at most five sample rows.
- Previewing a dataset does not persist data to Neon. This is the first connector milestone, not a full import pipeline.
- The commerce tables remain a sample business schema. The sample seeder has not been run as part of this work.

**Verification status**
- Files were committed through GitHub.
- No local dependency sync, API request, automated test, CSV fetch, or database import was executed by the assistant in this session. The new endpoints and connector require local verification.

**Next steps**
- Pull the latest `main` and run `uv sync`.
- Start FastAPI and check `GET /api/v1/connectors`.
- Preview a small CSV hosted on `raw.githubusercontent.com` through Swagger at `/docs`.
- Add automated tests for URL allowlisting, size limits, malformed CSV, and successful preview before implementing persistent imports.
- Then implement safe CSV/Parquet ingestion into isolated PostgreSQL schemas and a persistent dataset registry.


### 2026-12-30 — Public CSV import into Neon added

**Goal**
- Extend the public CSV connector from preview-only inspection to bounded imports that can later be analysed with SQL.

**Changes made**
- Extended PublicCsvConnector with a bounded load() operation. It accepts CSV downloads up to 5 MB, at most 100 columns, and at most 20,000 data rows.
- Added a service that normalizes external column headers, creates a uniquely named PostgreSQL table, inserts the CSV values, and registers dataset metadata in public_dataset_registry.
- Added POST /api/v1/datasets/import and GET /api/v1/datasets endpoints, plus request/response schemas.
- Updated README with API endpoints, limits, and implementation status.

**Technical decisions and limitations**
- Each import creates a new table with a generated identifier, so imports do not overwrite each other.
- Raw CSV values are stored as text initially. Type inference and profiling should be implemented after import correctness is tested.
- The dataset registry table is created idempotently by the import service using SQLAlchemy metadata; it is not yet managed by an Alembic revision. We should move it into a migration before treating the schema as production-ready.
- The initial URL allowlist is intentionally narrow. Provider URL handling and redirect validation need further hardening before accepting arbitrary user-submitted URLs in a public deployment.

**Verification status**
- GitHub changes were committed.
- The assistant did not run the application, download a dataset, execute the import, or verify the resulting Neon tables in this session. Local execution and data persistence remain unverified.

**Next steps**
- Pull latest main, run uv sync, and restart the API.
- Use /docs to import a small CSV from raw.githubusercontent.com.
- Check GET /api/v1/datasets and inspect the generated table in Neon.
- Add tests for the import service and move the registry table definition into Alembic before expanding connectors.


### 2026-12-30 — Initial React frontend added

**Goal**
- Add a usable visual interface so the developer can see and understand the backend capabilities as they are built.

**Changes made**
- Added a separate `frontend/` Vite + React application.
- Added Tailwind CSS v4 through the Vite plugin and Lucide icons.
- Added a workspace overview with dataset counts, row totals, connector availability, and Neon database status.
- Added a dataset page with search, imported dataset metadata, and a details view.
- Added a CSV import modal that calls the existing preview endpoint first and enables import only after a successful preview.
- Added an Ask InsightFlow page as a clearly labelled placeholder. It does not submit questions because Text-to-SQL and the AI workflow are not implemented.
- Added a small API client module and Vite development proxy for `/api` and `/health`, avoiding a local cross-origin setup while the frontend and backend run on separate ports.
- Updated README with frontend startup instructions.

**Technical decisions and trade-offs**
- Kept frontend and backend in separate directories so each has its own dependencies and development server.
- The browser calls the existing FastAPI endpoints; it does not connect directly to Neon or expose database credentials.
- Used a Vite proxy for local development. A deployed frontend will need a configured API base URL and appropriate backend CORS settings.
- The interface reflects only capabilities currently present in the API. Planned BigQuery and AI features are marked as planned/in development.

**Verification status**
- Frontend source files and documentation were committed to GitHub.
- No npm install, Vite build, browser test, or end-to-end API flow was run by the assistant. Treat this frontend as committed source code that still requires local verification.
- CSV import and preview behavior also remain subject to the earlier local verification step.

**How to run locally**
- Terminal 1: `uv run uvicorn insightflow_ai.main:app --reload`
- Terminal 2: `cd frontend`, then `npm install` and `npm run dev`.
- Open the Vite URL shown in the terminal (normally `http://localhost:5173`).

**Learning / interview topics**
- React components, props, state, and effects.
- How a frontend API client uses `fetch()` to call FastAPI endpoints.
- Why the browser talks to the backend rather than directly to PostgreSQL.
- How Vite's development proxy avoids local CORS configuration.
- Difference between a working dataset import screen and a placeholder AI chat screen.

**Next step**
- Pull the latest `main`, install frontend dependencies, start both servers, and test the dashboard and CSV preview/import flow.
- Fix any errors from the actual local run before adding more features.
