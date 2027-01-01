"""Profile imported datasets to prepare them for semantic retrieval and Text-to-SQL."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import MetaData, Table, func, select

from insightflow_ai.database import get_engine
from insightflow_ai.services.dataset_import import REGISTRY_TABLE, _registry


def _infer_type(values: list[str]) -> str:
    """Infer a conservative logical type from non-null text samples."""
    cleaned = [value.strip() for value in values if value is not None and value.strip()]
    if not cleaned:
        return "unknown"

    lowered = {value.lower() for value in cleaned}
    if lowered <= {"true", "false", "yes", "no", "0", "1"}:
        return "boolean"

    try:
        for value in cleaned:
            int(value)
        return "integer"
    except ValueError:
        pass

    try:
        for value in cleaned:
            Decimal(value)
        return "decimal"
    except (InvalidOperation, ValueError):
        pass

    try:
        for value in cleaned:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        return "timestamp"
    except ValueError:
        pass

    try:
        for value in cleaned:
            date.fromisoformat(value)
        return "date"
    except ValueError:
        return "text"


def profile_dataset(dataset_id: str) -> dict:
    """Return row and per-column quality statistics for one imported dataset."""
    engine = get_engine()
    metadata = MetaData()
    registry = _registry(metadata)
    metadata.create_all(engine, tables=[registry])

    with engine.connect() as connection:
        dataset = connection.execute(
            select(registry).where(registry.c.id == dataset_id)
        ).mappings().one_or_none()

        if dataset is None:
            raise LookupError("Dataset was not found.")

        table = Table(dataset["table_name"], MetaData(), autoload_with=connection)
        total_rows = connection.scalar(select(func.count()).select_from(table)) or 0
        columns = []

        for mapping in dataset["columns"]:
            column_name = mapping["database"]
            column = table.c[column_name]
            non_null_count = connection.scalar(
                select(func.count(column)).select_from(table)
            ) or 0
            distinct_count = connection.scalar(
                select(func.count(func.distinct(column))).select_from(table)
            ) or 0
            sample_values = connection.execute(
                select(column).where(column.is_not(None)).limit(500)
            ).scalars().all()

            columns.append({
                "name": mapping["original"],
                "database_name": column_name,
                "inferred_type": _infer_type([str(value) for value in sample_values]),
                "null_count": total_rows - non_null_count,
                "non_null_count": non_null_count,
                "distinct_count": distinct_count,
                "sample_values": [str(value) for value in sample_values[:5]],
            })

    return {
        "dataset_id": dataset["id"],
        "name": dataset["name"],
        "table_name": dataset["table_name"],
        "row_count": total_rows,
        "columns": columns,
    }
