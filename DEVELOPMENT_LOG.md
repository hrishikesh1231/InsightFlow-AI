

### 2027-01-01 — Dataset schema profiling foundation added

**Goal**
- Add a first profiling step after CSV import so InsightFlow can understand the structure and basic quality of imported datasets before semantic retrieval and Text-to-SQL.

**Changes made**
- Added `src/insightflow_ai/services/dataset_profiling.py`.
- Added `GET /api/v1/datasets/{dataset_id}/profile`.
- Added Pydantic response models for dataset and column profile output.
- The profiler retrieves dataset metadata from the registry, reflects the generated table, and calculates row count, null count, non-null count, and distinct count per column.
- Added conservative logical type inference over up to 500 non-null sample values per column: boolean, integer, decimal, timestamp, date, text, or unknown.
- Returns a small sample of up to five values per column for inspection.

**Why this matters**
- CSV imports currently store values as text. Profiling gives the next semantic-layer stage useful information about likely types and data quality.
- The profile is metadata about a dataset; it does not alter or cast the stored source values.
- Type inference is heuristic and must not be treated as a guaranteed schema. Ambiguous columns need explicit metadata or user confirmation.

**Technical decisions and trade-offs**
- Uses SQL aggregate queries for counts rather than loading the entire dataset into Python.
- Samples at most 500 values per column for type inference, keeping profiling bounded for the current import size limits.
- Uses SQLAlchemy table reflection because each imported CSV receives a generated table name.
- The current dataset registry still needs to be moved into an Alembic migration as a separate hardening task.

**Verification status**
- Changes are committed on the feature branch `feature/dataset-schema-profiling`.
- The assistant has not run the code against the user's Neon database or executed automated tests. Local verification is required before merging.
- The endpoint assumes the imported dataset table and registry record already exist.

**Next steps**
- Run the backend locally and call the profile endpoint for an imported dataset.
- Test empty columns, numeric-looking text, dates, booleans, nulls, and duplicate values.
- Add unit and integration tests, then expose the profile in the React dataset details view.
- Use the resulting metadata as input to the semantic catalog and later RAG retrieval.


### 2027-01-01 — Semantic catalog foundation added

**Goal**
- Add a business-meaning layer between physical dataset profiling and future retrieval/Text-to-SQL.

**Changes made**
- Added `services/semantic_catalog.py` with persistence and retrieval for dataset-level and column-level definitions.
- Added semantic catalog request/response schemas.
- Added `GET /api/v1/datasets/{dataset_id}/semantic-catalog` to read profile data enriched with saved business definitions.
- Added `POST /api/v1/datasets/{dataset_id}/semantic-catalog` to save a dataset description and column definitions.
- Column definitions support a business name, description, semantic type, and synonyms.
- Validates that supplied original column names exist in the selected imported dataset and rejects duplicates.
- Stores definitions separately from raw imported data; omitted column definitions are left unchanged.

**Why this matters**
- A database schema says what columns are called and how they are stored. A semantic catalog records what those columns mean to the business.
- This context will later be retrieved for relevant natural-language questions and supplied to the SQL-generation stage.
- Definitions are user-provided at this stage. The application does not invent business meaning from a column name.

**Verification status**
- Changes are committed on `feature/semantic-catalog`.
- The assistant has not executed the endpoints against the user's Neon database or run automated tests. Local verification is required.

**Next steps**
- Test creating and retrieving a semantic catalog for an imported dataset.
- Add tests for unknown columns, duplicate column definitions, and repeated updates.
- Then add relationship and metric definitions before implementing retrieval-augmented Text-to-SQL.

### 2027-01-01 — Dataset workspace and deletion workflow added

**Goal**
- Make dataset inspection and semantic metadata management available in the React application, and provide a safe way to permanently remove an imported dataset.

**Changes made**
- Added `DELETE /api/v1/datasets/{dataset_id}`.
- Added a dataset lifecycle service that verifies the dataset registry entry, restricts deletion to generated `dataset_*` tables, drops the physical table, removes semantic catalog rows when those tables exist, and removes the registry entry in one database transaction.
- Added frontend API methods for profile retrieval, semantic catalog retrieval/saving, and dataset deletion.
- Replaced the small dataset details modal with a dataset workspace page.
- The workspace displays profiling results, including inferred type, null count, distinct count and sample values.
- Added editable dataset and column business descriptions, business names, semantic types and synonyms.
- Added a permanent-delete action with a browser confirmation prompt and list refresh after success.
- Added a clear UI note that inferred types do not alter the current text storage type.

**Safety and limitations**
- Deletion is permanent. The confirmation prompt warns the user before the request is sent.
- Deletion uses the table name from the trusted registry, validates the generated table-name prefix, and performs the physical and metadata cleanup transactionally.
- Type inference is still descriptive only. Automatic type conversion has not been implemented; raw CSV columns remain text in PostgreSQL.
- Metric definitions, relationship definitions, RAG, Text-to-SQL, and automatic type conversion remain future work.

**Verification status**
- Source changes are committed on `feature/semantic-catalog`.
- The assistant has not run the application against the user's Neon database, run frontend build checks, or executed automated tests. The user must pull the branch and verify locally before relying on deletion in a real workspace.


### 2027-01-01 — Fix duplicate SQLAlchemy registry table definition

**Problem observed**
- The dataset DELETE endpoint returned HTTP 503.
- The backend traceback showed `sqlalchemy.exc.InvalidRequestError: Table 'public_dataset_registry' is already defined for this MetaData instance.`

**Root cause**
- `delete_dataset()` created a registry Table using `_registry(metadata)`.
- It then called `_semantic_tables(metadata)`, which also called `_registry(metadata)` with the same `MetaData` object.
- The `_registry()` helper always constructed a new Table instead of reusing the table already registered on that metadata object.

**Fix**
- Updated `services/dataset_import.py::_registry()` to return the existing registry Table from `metadata.tables` when it has already been defined.
- This makes table registration idempotent within a shared SQLAlchemy `MetaData` instance and fixes the duplicate-definition path used by dataset deletion.

**Verification status**
- Fix committed on `feature/semantic-catalog`.
- The assistant has not run the deletion endpoint against the user's Neon database or executed automated tests.
- User must pull the latest branch and retry deletion; if another error occurs, capture the backend traceback before making further changes.

**Next step**
- Verify deletion against a disposable imported test dataset first. Keep the Iris dataset until the endpoint has been verified successfully.


### 2027-01-01 — Type validation preview and typed analytics copy

**Goal**
- Make imported CSV data usable for SQL aggregations without destructively changing the original text-based import.

**Changes made**
- Added `services/dataset_types.py`.
- Added a type-conversion preview that scans every imported row and reports the proposed logical type, valid non-empty values, invalid non-empty values, and empty values for each column.
- Added conversion support for integer, decimal, boolean (true/false/yes/no), date, timestamp, text, and unknown values.
- Added an apply operation that creates a separate `typed_dataset_...` PostgreSQL table with typed columns and copies the rows into it.
- Invalid or empty values become SQL NULL in the typed copy; the original imported text table is preserved unchanged.
- Added `dataset_type_registry` metadata to record the typed table name, column types, and row count.
- Added GET preview and POST apply endpoints under `/api/v1/datasets/{dataset_id}/type-conversion`.
- Added frontend data-type validation table and a confirmation step before creating the typed copy. The UI warns that invalid non-empty values become NULL in the typed copy.
- Updated dataset deletion to remove the typed copy and its registry record as well as the raw table and semantic metadata.

**Design decisions**
- Keep raw imported data immutable. Type conversion creates a separate analytics-ready copy so the user can always recover the original source values.
- Preview scans the complete imported dataset rather than relying on the profiler's bounded sample.
- The initial implementation supports the current CSV size limit (up to 20,000 rows); it loads rows into application memory and is not yet designed for large-scale warehouse ingestion.
- The type registry is currently created through SQLAlchemy metadata at runtime. A future schema-hardening task should move this and the semantic registry tables into Alembic migrations.
- The typed copy is not yet consumed by Text-to-SQL; a later query-planning layer must resolve the typed table from the type registry.

**Verification status**
- Backend service, API routes, frontend controls, deletion cleanup, and this log entry are committed on `feature/semantic-catalog`.
- The assistant has not run a local Python test suite, frontend production build, or live Neon conversion. Treat this as implemented source code awaiting local verification.
- Do not apply conversion to important datasets until the preview and apply flow has been tested against a disposable dataset and the resulting PostgreSQL column types and values have been inspected.

**Next steps**
- Pull the branch and verify the Iris preview shows four decimal columns and one text column (assuming the imported Iris headers and values match the standard dataset).
- Create the typed copy only after reviewing the invalid-value counts.
- Verify the typed table in Neon and test numeric aggregation against it.
- Add automated tests for malformed numeric values, blanks, booleans, dates, timestamps, empty columns, repeat conversion, and deletion after conversion.

### 2027-01-01 — Storage-efficient logical type workflow

**Goal**
- Avoid creating a second physical copy of imported datasets merely to make inferred types available to future analytics.
- Keep the original imported data as the single source of truth and expose inferred types as metadata.

**Changes made**
- Removed the type-conversion preview/apply routes from the public FastAPI API.
- Removed typed-copy request/response schemas and frontend API calls.
- Removed the React action and workflow that created `typed_dataset_...` tables.
- Replaced the typed-copy panel with a logical type view showing the physical storage type (currently TEXT for CSV imports), inferred logical type, and null count.
- The dataset detail view now loads profiling and semantic catalog data without requesting a type-conversion preview.
- Kept the historical type-conversion service code and deletion cleanup for compatibility with any typed tables that may already exist. No new typed tables are created through the UI/API.

**Design decision**
- Imported CSV values remain stored once in their original table.
- Inferred logical types are descriptive metadata; they do not change PostgreSQL physical column types.
- Future analytical SQL must use validated, safe casts or expressions when a logical numeric/date operation is required. Never assume that a TEXT column can be aggregated as a native numeric column.
- Physical materialisation may be reconsidered later as an explicit performance optimisation for large/repeated workloads, not as the default ingestion workflow.

**Verification status**
- Source changes committed on `feature/semantic-catalog`.
- Not yet run locally against the user's Neon database or through a frontend production build. User must pull and verify the updated workspace.
- Existing typed tables, if any were created before this change, are not automatically removed by this update. The existing dataset deletion service still knows how to clean them up.

**Next steps**
- Verify the dataset workspace displays logical types and no longer offers typed-copy creation.
- Implement deterministic semantic suggestions during dataset profiling/import, with user edits remaining optional.
- Then build the Metric Catalog using verified logical types and semantic metadata.

### 2027-01-01 — Deterministic semantic suggestions

**Goal**
- Reduce manual semantic-catalog entry while avoiding unnecessary LLM calls and sending raw dataset contents to an external model.

**Changes made**
- Added deterministic semantic suggestions in `services/semantic_catalog.py` using the existing profile output.
- Dataset business name defaults to the imported dataset name.
- Dataset description is automatically generated from the dataset name, row count, and column count.
- Column business names are suggested from normalized column names.
- Column semantic types and descriptions are conservatively suggested from inferred logical type and distinct-value count.
- Existing user-defined semantic catalog entries always take precedence over generated suggestions.
- Suggestions are returned by the existing semantic catalog GET endpoint and prefill the existing React editor, so users only need to correct inaccurate suggestions.

**Limitations**
- These are rule-based suggestions, not AI-generated business definitions. Column names and statistical profiles cannot reliably reveal domain-specific meaning on their own.
- Suggestions intentionally use cautious wording and do not invent domain synonyms.
- The response marks whether a definition came from deterministic profiling or user input at service level; the current response schema may omit this provenance field until the UI needs to display it.

**Verification status**
- Code committed on `feature/semantic-catalog`.
- Local API, Neon, and frontend build verification remain pending.

### 2027-01-01 — Automatic semantic metadata generation; remove manual configuration

**Goal**
- Make dataset understanding an internal platform responsibility. Users import data; InsightFlow profiles and generates semantic metadata without requiring users to fill out or save descriptions.

**Changes made**
- Removed the Semantic Catalog editor and save interaction from the React dataset workspace.
- Removed the frontend API methods used to read and manually save semantic definitions from the workspace.
- Removed the POST semantic-catalog API route and its manual-input Pydantic schemas.
- Added `generate_semantic_catalog(dataset_id)`, which profiles a newly imported dataset, creates conservative deterministic dataset/column descriptions and semantic types, and persists them using the existing semantic metadata tables.
- Connected automatic semantic generation to the successful CSV import flow. The import endpoint now imports the dataset and then generates/persists its semantic metadata.
- Kept the GET semantic-catalog endpoint as an internal/read capability for future retrieval and Text-to-SQL components.
- Existing saved semantic metadata is not automatically overwritten on subsequent reads. The current import path generates metadata for newly imported datasets.

**Behaviour and limitations**
- No LLM is called; suggestions are deterministic from column names, inferred logical types, distinct counts and bounded profile samples. This avoids sending raw data to an external model and avoids API costs.
- Inferred meanings are not guaranteed business facts. The generated dataset description explicitly communicates that business meaning may be incomplete.
- If semantic generation fails after the physical dataset import succeeds, the current implementation may return an import error while the dataset itself has already been registered. A future reliability improvement should make this stage retryable and expose ingestion/metadata-generation status rather than implying the entire import rolled back.
- Existing datasets imported before this change are not backfilled automatically; they need a one-time backfill operation or re-import. Do not re-import duplicates without deleting the old test dataset first.

**Verification status**
- Changes committed on `feature/semantic-catalog`.
- Not yet verified with a local backend run, Neon database, or frontend production build.
- Verify a fresh Iris import creates semantic rows automatically and that the dataset workspace no longer displays a semantic editor or save button.

**Next steps**
- Add retryable/backfill support for existing datasets and robust import status handling.
- Improve conservative semantic inference and provenance.
- Then implement the Metric Catalog using internally generated metadata.



### 2027-01-01 — Read-only Semantic Catalog viewer

**Goal**
- Let users inspect the semantic metadata generated automatically during dataset import, while keeping manual editing out of the current workflow.

**Changes made**
- Added a frontend GET request for `/api/v1/datasets/{dataset_id}/semantic-catalog`.
- Dataset details now load the data profile and semantic catalog together.
- Replaced the generic automatic-understanding message with a read-only Semantic Catalog view showing dataset business name/description and each column's business name, description, semantic type, inferred logical type, and synonyms.
- Added an explicit note that AI-assisted editing is planned but is not available yet.
- Removed the stale frontend semantic-save method and removed an obsolete `SemanticCatalogRequest` import from the FastAPI entry point.

**Design decision**
- The catalog is visible for transparency, but this screen cannot mutate metadata. Future AI editing should propose and validate changes before saving them, with provenance/history rather than silently overwriting generated definitions.
- No dataset rows are duplicated; this view reads the existing semantic metadata and profile APIs.

**Verification status**
- Source updates are committed to `feature/semantic-catalog`.
- The assistant has not run the React production build or exercised the API against the user's Neon database. Pull and verify locally before relying on the UI.


### 2027-01-02 — Initial relationship discovery

**Goal**
- Detect likely foreign-key relationships between imported datasets so future SQL generation can choose joins using evidence rather than guessing.

**Changes made**
- Added a relationship-discovery service that compares a selected dataset with other registered datasets.
- Candidate columns must follow recognizable key naming conventions (for example, a `customer_id` source column and an `id` column in a dataset named `customers`).
- The service samples up to 1,000 non-null values per candidate column, then measures source-value coverage and target uniqueness.
- Candidate relationships are persisted in `dataset_relationship_catalog` with confidence, match counts, coverage, uniqueness, and a human-readable evidence summary.
- Added POST `/api/v1/datasets/{dataset_id}/relationships/discover`.
- Added a Relationship Discovery panel to the dataset workspace with an explicit scan action and read-only results.
- Discovery is on-demand; it does not run on every page load or modify imported data.

**Important limitations**
- This is a heuristic first version, not authoritative foreign-key discovery. It can miss relationships with unusual names and can produce false positives when sampled values coincidentally overlap.
- Samples are bounded and currently use the first 1,000 non-null values; they are not randomized. A later version should use database-side sampling and broader profiling for large tables.
- The current version only considers recognizable column-name pairs and only accepts candidates with at least 50% source-value coverage and 80% target uniqueness.
- Relationship catalog table creation currently follows the project's runtime SQLAlchemy metadata pattern; it should be moved into an Alembic migration before production use.
- Automated tests, frontend build, and live Neon verification have not been run from this environment.

**Next**
- Test using two datasets with known matching keys (for example, orders and customers); a single Iris dataset should correctly produce no cross-dataset relationships.


### 2027-01-02 — Data Workspaces

**Goal**
- Allow multiple imported datasets to be grouped for future cross-dataset analysis without duplicating source rows.

**Implemented**
- Added Alembic migration `20270102_0002` for `workspaces` and `workspace_datasets`.
- Added backend operations to create/list workspaces, read workspace details, add an existing dataset, and remove a dataset.
- Added REST endpoints under `/api/v1/workspaces`.
- Added a Data Workspaces navigation page in React with workspace creation, selection, dataset membership management, and refresh.
- Workspace membership stores dataset IDs; the physical imported dataset table remains the only copy of the source rows.

**Not yet implemented**
- Workspace-scoped relationship discovery and join graph.
- Question answering, safe SQL generation/execution, and report output.
- Dataset deletion now removes its workspace membership references in the same transaction. Workspace deletion is not yet exposed.

**Verification**
- Changes committed to `feature/semantic-catalog`.
- No local backend tests, migration against Neon, or frontend production build have been run in this environment. Run the migration before starting the API.


### 2027-01-02 — Workspace-scoped relationship discovery

**Goal**
- Discover likely joins among datasets in the selected workspace, rather than scanning every dataset imported into the account.

**Changes made**
- Extended relationship discovery with an optional allowlist of candidate dataset IDs.
- Added workspace discovery that reads workspace membership and scans each member only against other members.
- Added POST /api/v1/workspaces/{workspace_id}/relationships/discover.
- Added a workspace UI action and read-only results table showing source/target datasets, join columns, heuristic confidence, and matching-value evidence.
- Duplicate reverse-direction candidates are collapsed for display.
- Discovery remains on-demand and does not copy or alter source rows.

**Limitations**
- The relationship catalog remains a runtime-created table and should later be formalized through an Alembic migration.
- Confidence is a heuristic score, not a calibrated probability or proof of referential integrity.
- Discovery uses bounded first-1,000-value samples and recognizable key names; it can miss valid relationships and produce false positives.
- This is not yet a multi-hop join graph or executable join plan.

**Verification**
- Source and frontend changes committed on feature/semantic-catalog.
- No Python test suite, React production build, or live Neon execution was run from this environment.
- Verify with two datasets containing a known matching key; a workspace with fewer than two datasets should return a clear message.



### 2027-01-02 — Make single-dataset workspaces first-class

**Goal**
- Ensure a workspace can contain one dataset and does not imply that multiple datasets are required for analysis.

**Changes made**
- Updated the Data Workspaces page heading and description to describe general data analysis, not only multi-dataset analysis.
- Changed the empty-workspace guidance: adding one dataset is sufficient to prepare a workspace; more datasets can be added later when a question requires them.
- Kept relationship discovery as an optional cross-dataset capability. Its action remains disabled when fewer than two datasets are present because there is no cross-dataset relationship to discover.
- Added an explicit explanation that a single-dataset workspace remains valid even though relationship discovery is unavailable.

**Architecture clarification**
- Dataset count must not be a prerequisite for future question answering or SQL generation.
- A one-dataset question uses that dataset's schema, profile, and semantic metadata. Relationship discovery and JOIN planning are only relevant when a question spans multiple datasets.
- This UI change removes the misleading two-dataset requirement; it does not claim that the natural-language SQL analysis engine is already implemented.

**Verification**
- Frontend and development log changes committed on `feature/semantic-catalog`.
- No local React build or browser test was run from this environment.


### 2027-01-02 — Gemini integration and first SQL drafting workflow

**Goal**
- Connect InsightFlow AI to the user's chosen Gemini API provider and make the Ask InsightFlow screen produce a SQL draft for a selected data workspace.

**Changes made**
- Added the official `google-genai` Python SDK dependency.
- Added `GEMINI_API_KEY` and configurable `GEMINI_MODEL` settings. The default model is `gemini-3.8-flash`; it can be overridden in the local environment.
- Added a Gemini service that sends the user's question plus workspace schema and semantic metadata and requests structured JSON containing SQL, explanation, and assumptions.
- Added POST `/api/v1/workspaces/{workspace_id}/sql/draft`.
- Connected the React Ask InsightFlow screen to workspace selection and the SQL-draft endpoint.
- The Gemini prompt receives schema, row counts, inferred logical types, and semantic descriptions. It does not include profiled sample values or raw dataset rows.
- Added a visible warning that generated SQL is a draft only and is not validated or executed.

**Safety boundary**
- This milestone does not execute model-generated SQL. The generated statement is untrusted output.
- SQL parsing/allowlist validation, read-only database execution, query timeout, and result presentation must be implemented before any execution feature is enabled.
- Gemini free-tier quotas, model availability, and data-use terms are controlled by Google and may change. Do not send confidential business metadata without reviewing the provider's terms and the user's data policy.

**Local setup**
- Add `GEMINI_API_KEY` to the backend `.env` file. Never commit the actual key.
- Run `uv sync` to install `google-genai`.
- Restart FastAPI, then open Ask InsightFlow, select a workspace, and submit a question.

**Verification status**
- Source changes committed to `feature/semantic-catalog`.
- No Gemini API call, Python test suite, frontend production build, or live Neon integration test was run in this environment. The configured model name must be confirmed as available to the user's AI Studio API key.

**Next**
- Add SQLGlot validation and database-side read-only protections. Only after those safeguards pass should InsightFlow execute the generated query.


### 2027-01-02 — Ask InsightFlow generation and response UX

**Goal**
- Make the SQL-drafting interaction communicate progress clearly and present the generated draft as an assistant response.

**Changes made**
- Added a visible in-progress state with three honest stages: understanding the question, generating SQL with Gemini, and preparing the draft.
- Added a progress indicator and disabled duplicate submissions while a request is pending.
- Kept the submitted question visible alongside the generated response.
- Reworked the result panel with a draft-ready status, SQL copy action, explanation, assumptions, model label, and explicit not-executed notice.
- Added a retry action when the request fails and clearer messaging that SQL validation and execution are not available yet.
- Added responsive styling for smaller screens.

**Important behaviour**
- The progress stages are UI feedback, not backend workflow telemetry. The UI does not claim SQL validation or execution has occurred.
- The SQL remains an untrusted draft. No database query is executed by this change.
- The progress transition uses a short display timer to avoid an instantaneous loading flash; it does not measure Gemini's internal processing stages.

**Verification**
- Frontend source and styles committed to `feature/semantic-catalog`.
- No frontend production build or browser automation was run by the assistant. Pull the branch and verify loading, success, error, retry, copy, and mobile layout locally.


### 2027-01-02 — SQL draft validation with SQLGlot

**Goal**
- Add a validation checkpoint after Gemini drafts SQL and before any future execution capability.

**Changes made**
- Added SQLGlot as a backend dependency and created `services/sql_validation.py`.
- The validator parses SQL using the PostgreSQL dialect, requires exactly one statement, allows SELECT/UNION-style query roots, rejects DML/DDL/command nodes, and rejects `SELECT INTO`.
- Checks referenced physical tables against datasets in the selected workspace and checks referenced columns against workspace schema metadata.
- Added `validation_status` and `validation_errors` to the SQL draft response.
- Connected validation to the existing SQL-draft endpoint; Gemini generation remains separate and SQL is still never executed.
- Updated Ask InsightFlow to show validation status and actionable validation errors separately from execution status.
- Added pytest cases for valid SELECT, DELETE, unknown table, unknown column, multiple statements, and SELECT INTO.

**Limitations and safety boundary**
- This is a first conservative application-level validator, not a complete SQL security boundary. Unqualified columns are currently checked against the workspace-wide column set, not resolved for ambiguity across every query scope. Complex nested queries, CTE lineage, and advanced SQL constructs need further tests and stricter scope-aware validation.
- A parsed SELECT can still call database functions with side effects or consume excessive resources. Do not execute generated SQL until a dedicated least-privilege read-only database role, statement timeout, row limits, and transaction safeguards are implemented.
- Validation passing confirms only the implemented structural/schema checks. It does not prove business correctness or that the query will execute successfully.

**Verification status**
- Source changes and automated test cases committed to `feature/semantic-catalog`.
- Tests, dependency resolution, and frontend production build have not been run in the assistant environment. Run `uv sync`, `uv run pytest`, and `npm run build` locally and report any failures before enabling execution.


### 2027-01-02 — Read-only SQL execution foundation

**Goal**
- Add an explicit execution step after SQL draft validation, without reusing the application's dataset-management database credential.

**Changes made**
- Added optional `QUERY_DATABASE_URL`, query timeout and maximum result-row settings.
- Added a separate SQLAlchemy query engine and execution service.
- Re-parses SQL as PostgreSQL, applies a bounded SQL LIMIT, opens a transaction in read-only mode, sets PostgreSQL statement and idle-transaction timeouts, and returns JSON-safe rows.
- Added `POST /api/v1/workspaces/{workspace_id}/sql/execute`; it rebuilds the selected workspace schema, validates the submitted SQL again, and executes only when validation passes.
- Added frontend Run query action and tabular result display. Execution is disabled unless validation passed.
- Documented the separate connection variables in `.env.example`.

**Mandatory deployment setup**
- `QUERY_DATABASE_URL` must connect as a dedicated PostgreSQL login role with SELECT privileges only on approved dataset tables. Do not point it at the application owner/admin credential.
- The query role needs schema USAGE and SELECT on current dataset tables. Configure default privileges for the dataset-owner role so newly imported dataset tables are readable by the query role.
- If `QUERY_DATABASE_URL` is unset, execution intentionally fails closed. Existing import and management APIs continue using `DATABASE_URL`.

**Limitations / safety**
- Application-level SQLGlot validation plus `SET TRANSACTION READ ONLY` is defense in depth, not a substitute for a genuinely restricted PostgreSQL role. A read-only role must not own tables or have elevated privileges.
- The result cap bounds returned rows and generated SQL LIMIT; statement timeout limits runtime. This is an early implementation, not a multi-tenant production security review.
- No frontend build, test suite, Neon permission test, or live query execution was run by the assistant. Validate locally before relying on it.
