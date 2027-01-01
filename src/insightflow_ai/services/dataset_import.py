"""Persist imported public datasets in generated PostgreSQL tables."""

import re
from uuid import uuid4

from sqlalchemy import Column, Integer, MetaData, String, Table, insert, select

from insightflow_ai.database import get_engine

REGISTRY_TABLE = "public_dataset_registry"


def _registry(metadata: MetaData) -> Table:
    """Return the registry table, defining it only once per MetaData."""
    existing = metadata.tables.get(f"public.{REGISTRY_TABLE}") or metadata.tables.get(REGISTRY_TABLE)
    if existing is not None:
        return existing

    return Table(
        REGISTRY_TABLE, metadata,
        Column("id", String(32), primary_key=True),
        Column("name", String(120), nullable=False),
        Column("connector_type", String(50), nullable=False),
        Column("source_url", String(2048), nullable=False),
        Column("table_name", String(63), nullable=False, unique=True),
        Column("columns", __import__("sqlalchemy").JSON, nullable=False),
        Column("row_count", Integer, nullable=False),
    )


def _safe_column_names(columns: list[str]) -> list[str]:
    result: list[str] = []
    used: set[str] = set()
    for index, original in enumerate(columns, start=1):
        name = re.sub(r"[^a-zA-Z0-9_]+", "_", original.strip().lower()).strip("_") or f"column_{index}"
        if name[0].isdigit():
            name = f"col_{name}"
        name = name[:50]
        candidate, suffix = name, 2
        while candidate in used:
            candidate, suffix = f"{name[:45]}_{suffix}", suffix + 1
        used.add(candidate)
        result.append(candidate)
    return result


def import_public_csv(name: str, source_url: str, columns: list[str], rows: list[dict]) -> dict:
    """Create a unique dataset table and register it atomically."""
    engine = get_engine()
    dataset_id = uuid4().hex
    table_name = f"dataset_{dataset_id}"
    safe_columns = _safe_column_names(columns)
    metadata = MetaData()
    dataset_table = Table(
        table_name, metadata,
        Column("_row_id", Integer, primary_key=True, autoincrement=True),
        *(Column(column, String, nullable=True) for column in safe_columns),
    )
    registry = _registry(metadata)
    metadata.create_all(engine, tables=[registry])
    mapping = dict(zip(columns, safe_columns, strict=True))
    prepared = [{mapping[key]: value for key, value in row.items()} for row in rows]
    with engine.begin() as connection:
        dataset_table.create(connection)
        if prepared:
            connection.execute(insert(dataset_table), prepared)
        connection.execute(insert(registry).values(
            id=dataset_id, name=name, connector_type="public_csv_url",
            source_url=source_url, table_name=table_name,
            columns=[{"original": old, "database": new} for old, new in mapping.items()],
            row_count=len(prepared),
        ))
    return {
        "id": dataset_id, "name": name, "table_name": table_name,
        "columns": [{"original": old, "database": new} for old, new in mapping.items()],
        "row_count": len(prepared),
    }


def list_imported_datasets() -> list[dict]:
    """List registered dataset metadata."""
    metadata = MetaData()
    registry = _registry(metadata)
    metadata.create_all(get_engine(), tables=[registry])
    with get_engine().connect() as connection:
        return [dict(row) for row in connection.execute(select(registry).order_by(registry.c.name)).mappings()]
