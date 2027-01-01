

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
