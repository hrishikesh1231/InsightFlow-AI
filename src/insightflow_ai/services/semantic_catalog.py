"""Store and retrieve business meaning for imported datasets and columns."""

from sqlalchemy import (
    Column, DateTime, ForeignKey, JSON, MetaData, String, Table, Text,
    and_, func, insert, select, update,
)

from insightflow_ai.database import get_engine
from insightflow_ai.services.dataset_import import _registry
from insightflow_ai.services.dataset_profiling import profile_dataset


def _semantic_tables(metadata: MetaData) -> tuple[Table, Table]:
    """Define semantic catalog tables alongside the existing dataset registry."""
    registry = _registry(metadata)
    dataset_catalog = Table(
        "dataset_semantic_catalog",
        metadata,
        Column("dataset_id", String(32), ForeignKey(f"{registry.name}.id", ondelete="CASCADE"), primary_key=True),
        Column("business_name", String(120), nullable=True),
        Column("description", Text, nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    column_catalog = Table(
        "column_semantic_catalog",
        metadata,
        Column("dataset_id", String(32), ForeignKey(f"{registry.name}.id", ondelete="CASCADE"), primary_key=True),
        Column("database_column", String(63), primary_key=True),
        Column("original_name", String(255), nullable=False),
        Column("business_name", String(120), nullable=True),
        Column("description", Text, nullable=True),
        Column("semantic_type", String(30), nullable=False, default="unknown"),
        Column("synonyms", JSON, nullable=False, default=list),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    return dataset_catalog, column_catalog


def save_semantic_catalog(dataset_id: str, payload: dict) -> dict:
    """Save dataset meaning and upsert semantic definitions for supplied columns."""
    engine = get_engine()
    metadata = MetaData()
    registry = _registry(metadata)
    dataset_catalog, column_catalog = _semantic_tables(metadata)
    metadata.create_all(engine)

    with engine.begin() as connection:
        dataset = connection.execute(
            select(registry).where(registry.c.id == dataset_id)
        ).mappings().one_or_none()
        if dataset is None:
            raise LookupError("Dataset was not found.")

        allowed_columns = {item["original"]: item["database"] for item in dataset["columns"]}
        supplied = payload.get("columns", [])
        seen: set[str] = set()
        for item in supplied:
            original_name = item["original_name"]
            if original_name in seen:
                raise ValueError(f"Column '{original_name}' was supplied more than once.")
            seen.add(original_name)
            if original_name not in allowed_columns:
                raise ValueError(f"Column '{original_name}' does not exist in this dataset.")

        existing_dataset = connection.execute(
            select(dataset_catalog.c.dataset_id).where(dataset_catalog.c.dataset_id == dataset_id)
        ).first()
        dataset_values = {
            "business_name": payload.get("business_name"),
            "description": payload["description"],
            "updated_at": func.now(),
        }
        if existing_dataset:
            connection.execute(
                update(dataset_catalog).where(dataset_catalog.c.dataset_id == dataset_id).values(**dataset_values)
            )
        else:
            connection.execute(insert(dataset_catalog).values(dataset_id=dataset_id, **dataset_values))

        for item in supplied:
            database_column = allowed_columns[item["original_name"]]
            values = {
                "original_name": item["original_name"],
                "business_name": item.get("business_name"),
                "description": item.get("description"),
                "semantic_type": item.get("semantic_type", "unknown"),
                "synonyms": item.get("synonyms", []),
                "updated_at": func.now(),
            }
            condition = and_(
                column_catalog.c.dataset_id == dataset_id,
                column_catalog.c.database_column == database_column,
            )
            exists = connection.execute(
                select(column_catalog.c.dataset_id).where(condition)
            ).first()
            if exists:
                connection.execute(update(column_catalog).where(condition).values(**values))
            else:
                connection.execute(
                    insert(column_catalog).values(
                        dataset_id=dataset_id, database_column=database_column, **values
                    )
                )

    return get_semantic_catalog(dataset_id)


def _suggest_column_semantics(column: dict) -> dict:
    """Generate conservative, deterministic suggestions from profile metadata."""
    original = column["name"]
    words = original.replace("_", " ").replace("-", " ").strip()
    inferred = column["inferred_type"]
    distinct = column["distinct_count"]
    if inferred in {"integer", "decimal"}:
        semantic_type = "measure"
        description = f"Numeric measure inferred from the values in {original}."
    elif inferred in {"date", "timestamp"}:
        semantic_type = "timestamp"
        description = f"Date/time field inferred from the values in {original}."
    elif inferred == "boolean":
        semantic_type = "attribute"
        description = f"Boolean attribute inferred from the values in {original}."
    elif inferred == "text" and distinct <= 50:
        semantic_type = "category"
        description = f"Categorical field with {distinct} distinct values."
    else:
        semantic_type = "attribute"
        description = f"Text or categorical attribute represented by {original}."
    return {
        "business_name": words.title() if words else original,
        "description": description,
        "semantic_type": semantic_type,
        "synonyms": [],
        "suggestion_source": "deterministic_profile",
    }


def generate_semantic_catalog(dataset_id: str) -> dict:
    """Generate and persist conservative semantic metadata after dataset import."""
    profile = profile_dataset(dataset_id)
    suggestions = [_suggest_column_semantics(column) for column in profile["columns"]]
    payload = {
        "business_name": profile["name"],
        "description": (
            f"Imported dataset '{profile['name']}' with {profile['row_count']} rows "
            f"and {len(profile['columns'])} columns. Description inferred from dataset "
            "structure and profiling; business meaning may be incomplete."
        ),
        "columns": [
            {
                "original_name": column["name"],
                "business_name": suggestion["business_name"],
                "description": suggestion["description"],
                "semantic_type": suggestion["semantic_type"],
                "synonyms": suggestion["synonyms"],
            }
            for column, suggestion in zip(profile["columns"], suggestions, strict=True)
        ],
    }
    return save_semantic_catalog(dataset_id, payload)


def get_semantic_catalog(dataset_id: str) -> dict:
    """Return business definitions alongside the profiled physical columns."""
    engine = get_engine()
    metadata = MetaData()
    registry = _registry(metadata)
    dataset_catalog, column_catalog = _semantic_tables(metadata)
    metadata.create_all(engine)

    with engine.connect() as connection:
        dataset = connection.execute(
            select(registry).where(registry.c.id == dataset_id)
        ).mappings().one_or_none()
        if dataset is None:
            raise LookupError("Dataset was not found.")

        semantic_dataset = connection.execute(
            select(dataset_catalog).where(dataset_catalog.c.dataset_id == dataset_id)
        ).mappings().one_or_none()
        semantic_columns = connection.execute(
            select(column_catalog).where(column_catalog.c.dataset_id == dataset_id)
        ).mappings().all()

    semantic_by_column = {row["database_column"]: dict(row) for row in semantic_columns}
    profile = profile_dataset(dataset_id)
    columns = []
    for column in profile["columns"]:
        semantic = semantic_by_column.get(column["database_name"])
        suggestions = _suggest_column_semantics(column)
        columns.append({
            **column,
            "business_name": semantic["business_name"] if semantic else suggestions["business_name"],
            "description": semantic["description"] if semantic else suggestions["description"],
            "semantic_type": semantic["semantic_type"] if semantic else suggestions["semantic_type"],
            "synonyms": semantic["synonyms"] if semantic else suggestions["synonyms"],
            "suggestion_source": "user_defined" if semantic else suggestions["suggestion_source"],
        })

    suggested_dataset_description = (
        f"Imported dataset '{dataset['name']}' containing {profile['row_count']} rows "
        f"and {len(profile['columns'])} columns. Column meanings are automatically suggested "
        "from column names and profiling results and may need business confirmation."
    )
    return {
        "dataset_id": dataset_id,
        "name": dataset["name"],
        "business_name": semantic_dataset["business_name"] if semantic_dataset else dataset["name"],
        "description": semantic_dataset["description"] if semantic_dataset else suggested_dataset_description,
        "columns": columns,
    }
