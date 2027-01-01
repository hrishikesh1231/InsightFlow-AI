"""Validate inferred CSV column types and create a typed analytics copy."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Integer, MetaData, Numeric, String,
    Table, Text, delete, insert, select,
)

from insightflow_ai.database import get_engine
from insightflow_ai.services.dataset_import import _registry
from insightflow_ai.services.dataset_profiling import _infer_type

TYPE_REGISTRY = "dataset_type_registry"
TYPE_MAP = {
    "integer": Integer,
    "decimal": Numeric(30, 10),
    "boolean": Boolean,
    "date": Date,
    "timestamp": DateTime(timezone=True),
    "text": Text,
    "unknown": Text,
}


def _type_registry(metadata: MetaData, registry: Table) -> Table:
    existing = metadata.tables.get(f"public.{TYPE_REGISTRY}") or metadata.tables.get(TYPE_REGISTRY)
    if existing is not None:
        return existing
    return Table(
        TYPE_REGISTRY, metadata,
        Column("dataset_id", String(32), primary_key=True),
        Column("table_name", String(63), nullable=False, unique=True),
        Column("column_types", __import__("sqlalchemy").JSON, nullable=False),
        Column("row_count", Integer, nullable=False),
    )


def _convert(value: str | None, inferred_type: str):
    if value is None or not value.strip():
        return None
    value = value.strip()
    try:
        if inferred_type == "integer":
            return int(value)
        if inferred_type == "decimal":
            return Decimal(value)
        if inferred_type == "boolean":
            lowered = value.lower()
            if lowered in {"true", "yes"}:
                return True
            if lowered in {"false", "no"}:
                return False
            raise ValueError("Not a supported boolean")
        if inferred_type == "date":
            return date.fromisoformat(value)
        if inferred_type == "timestamp":
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        return value
    except (ValueError, InvalidOperation, OverflowError):
        return None


def _load_dataset(connection, dataset_id: str):
    metadata = MetaData()
    registry = _registry(metadata)
    dataset = connection.execute(
        select(registry).where(registry.c.id == dataset_id)
    ).mappings().one_or_none()
    if dataset is None:
        raise LookupError("Dataset was not found.")
    raw_table = Table(dataset["table_name"], MetaData(), autoload_with=connection)
    rows = connection.execute(select(raw_table)).mappings().all()
    return dataset, raw_table, rows


def preview_type_conversion(dataset_id: str) -> dict:
    """Infer types from every row and count values that cannot be converted."""
    with get_engine().connect() as connection:
        dataset, raw_table, rows = _load_dataset(connection, dataset_id)
        columns = []
        for mapping in dataset["columns"]:
            name = mapping["database"]
            values = [row[name] for row in rows if row[name] is not None and str(row[name]).strip()]
            inferred = _infer_type([str(value) for value in values])
            invalid = sum(1 for value in values if _convert(str(value), inferred) is None)
            columns.append({
                "name": mapping["original"],
                "database_name": name,
                "inferred_type": inferred,
                "valid_count": len(values) - invalid,
                "invalid_count": invalid,
                "null_count": len(rows) - len(values),
            })
    return {
        "dataset_id": dataset_id,
        "name": dataset["name"],
        "row_count": len(rows),
        "columns": columns,
        "safe_to_apply": all(item["invalid_count"] == 0 for item in columns),
    }


def apply_type_conversion(dataset_id: str) -> dict:
    """Create a typed copy; never modify or drop the raw imported table."""
    engine = get_engine()
    metadata = MetaData()
    registry = _registry(metadata)
    type_registry = _type_registry(metadata, registry)
    metadata.create_all(engine, tables=[type_registry])

    with engine.begin() as connection:
        dataset, raw_table, rows = _load_dataset(connection, dataset_id)
        existing = connection.execute(
            select(type_registry).where(type_registry.c.dataset_id == dataset_id)
        ).mappings().one_or_none()

        column_types = {}
        typed_columns = [Column("_row_id", Integer, primary_key=True)]
        for mapping in dataset["columns"]:
            name = mapping["database"]
            values = [row[name] for row in rows if row[name] is not None and str(row[name]).strip()]
            inferred = _infer_type([str(value) for value in values])
            column_types[name] = inferred
            typed_columns.append(Column(name, TYPE_MAP.get(inferred, Text), nullable=True))

        typed_table_name = f"typed_{dataset['table_name']}"
        typed_table = Table(typed_table_name, MetaData(), *typed_columns)

        if existing:
            old_name = existing["table_name"]
            if old_name != typed_table_name:
                old_table = Table(old_name, MetaData(), autoload_with=connection)
                old_table.drop(connection)
            connection.execute(delete(type_registry).where(type_registry.c.dataset_id == dataset_id))

        typed_table.drop(connection, checkfirst=True)
        typed_table.create(connection)

        prepared = []
        for row in rows:
            converted = {"_row_id": row["_row_id"]}
            for mapping in dataset["columns"]:
                name = mapping["database"]
                converted[name] = _convert(row[name], column_types[name])
            prepared.append(converted)
        if prepared:
            connection.execute(insert(typed_table), prepared)

        connection.execute(insert(type_registry).values(
            dataset_id=dataset_id,
            table_name=typed_table_name,
            column_types=column_types,
            row_count=len(rows),
        ))

    return {
        "dataset_id": dataset_id,
        "raw_table_name": dataset["table_name"],
        "typed_table_name": typed_table_name,
        "row_count": len(rows),
        "column_types": column_types,
        "raw_data_preserved": True,
    }
