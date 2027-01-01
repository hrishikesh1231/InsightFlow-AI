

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
