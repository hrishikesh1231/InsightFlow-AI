"""Dataset lifecycle operations for imported datasets."""

from sqlalchemy import MetaData, delete, inspect, select, Table

from insightflow_ai.database import get_engine
from insightflow_ai.services.dataset_import import _registry
from insightflow_ai.services.semantic_catalog import _semantic_tables
from insightflow_ai.services.dataset_types import _type_registry


def delete_dataset(dataset_id: str) -> dict:
    """Delete a dataset table and its catalog metadata in one transaction."""
    engine = get_engine()
    metadata = MetaData()
    registry = _registry(metadata)
    dataset_catalog, column_catalog = _semantic_tables(metadata)
    type_registry = _type_registry(metadata, registry)

    with engine.begin() as connection:
        dataset = connection.execute(
            select(registry).where(registry.c.id == dataset_id)
        ).mappings().one_or_none()
        if dataset is None:
            raise LookupError("Dataset was not found.")

        table_name = dataset["table_name"]
        if not table_name.startswith("dataset_"):
            raise ValueError("Refusing to delete a table outside the dataset namespace.")

        existing_tables = inspect(connection)
        if existing_tables.has_table(table_name):
            physical_table = Table(table_name, MetaData(), autoload_with=connection)
            physical_table.drop(connection)

        if existing_tables.has_table(type_registry.name):
            typed_record = connection.execute(
                select(type_registry).where(type_registry.c.dataset_id == dataset_id)
            ).mappings().one_or_none()
            if typed_record:
                typed_table_name = typed_record["table_name"]
                if typed_table_name.startswith("typed_dataset_") and existing_tables.has_table(typed_table_name):
                    Table(typed_table_name, MetaData(), autoload_with=connection).drop(connection)
                connection.execute(
                    delete(type_registry).where(type_registry.c.dataset_id == dataset_id)
                )

        if existing_tables.has_table(column_catalog.name):
            connection.execute(
                delete(column_catalog).where(column_catalog.c.dataset_id == dataset_id)
            )
        if existing_tables.has_table(dataset_catalog.name):
            connection.execute(
                delete(dataset_catalog).where(dataset_catalog.c.dataset_id == dataset_id)
            )

        # Remove workspace references before deleting the dataset registry row.
        if existing_tables.has_table("workspace_datasets"):
            workspace_memberships = Table(
                "workspace_datasets", MetaData(), autoload_with=connection
            )
            connection.execute(
                delete(workspace_memberships).where(
                    workspace_memberships.c.dataset_id == dataset_id
                )
            )

        connection.execute(delete(registry).where(registry.c.id == dataset_id))

    return {"id": dataset_id, "name": dataset["name"], "table_name": table_name, "deleted": True}
