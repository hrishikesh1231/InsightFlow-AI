"""Workspace operations. Workspaces reference datasets; they never copy dataset rows."""

from sqlalchemy import MetaData, Table, Column, String, Text, DateTime, Integer, select, insert, delete, func
from sqlalchemy.exc import IntegrityError

from insightflow_ai.database import get_engine
from insightflow_ai.services.dataset_import import _registry


def _workspace_tables(connection):
    metadata = MetaData()
    workspaces = Table(
        "workspaces", metadata,
        Column("id", String(32), primary_key=True),
        Column("name", String(120), nullable=False),
        Column("description", Text),
        Column("created_at", DateTime(timezone=True), nullable=False),
        autoload_with=connection,
        extend_existing=True,
    )
    memberships = Table(
        "workspace_datasets", metadata,
        Column("workspace_id", String(32), primary_key=True),
        Column("dataset_id", String(32), primary_key=True),
        Column("added_at", DateTime(timezone=True), nullable=False),
        autoload_with=connection,
        extend_existing=True,
    )
    registry = _registry(metadata)
    return workspaces, memberships, registry


def _workspace_payload(connection, workspace_id, workspaces, memberships, registry):
    workspace = connection.execute(select(workspaces).where(workspaces.c.id == workspace_id)).mappings().first()
    if workspace is None:
        raise LookupError("Workspace was not found.")
    datasets = connection.execute(
        select(registry.c.id, registry.c.name, registry.c.table_name, registry.c.row_count, memberships.c.added_at)
        .select_from(memberships.join(registry, memberships.c.dataset_id == registry.c.id))
        .where(memberships.c.workspace_id == workspace_id)
        .order_by(memberships.c.added_at)
    ).mappings().all()
    return {**dict(workspace), "datasets": [dict(row) for row in datasets], "dataset_count": len(datasets)}


def list_workspaces():
    with get_engine().connect() as connection:
        workspaces, memberships, registry = _workspace_tables(connection)
        ids = connection.execute(select(workspaces.c.id).order_by(workspaces.c.created_at.desc())).scalars().all()
        return [_workspace_payload(connection, item, workspaces, memberships, registry) for item in ids]


def create_workspace(name: str, description: str | None = None):
    from uuid import uuid4
    with get_engine().begin() as connection:
        workspaces, memberships, registry = _workspace_tables(connection)
        workspace_id = uuid4().hex
        connection.execute(insert(workspaces).values(
            id=workspace_id, name=name.strip(),
            description=(description or "").strip() or None,
            created_at=func.now(),
        ))
        return _workspace_payload(connection, workspace_id, workspaces, memberships, registry)


def get_workspace(workspace_id: str):
    with get_engine().connect() as connection:
        workspaces, memberships, registry = _workspace_tables(connection)
        return _workspace_payload(connection, workspace_id, workspaces, memberships, registry)


def add_dataset(workspace_id: str, dataset_id: str):
    with get_engine().begin() as connection:
        workspaces, memberships, registry = _workspace_tables(connection)
        if connection.execute(select(workspaces.c.id).where(workspaces.c.id == workspace_id)).first() is None:
            raise LookupError("Workspace was not found.")
        if connection.execute(select(registry.c.id).where(registry.c.id == dataset_id)).first() is None:
            raise LookupError("Dataset was not found.")
        exists = connection.execute(select(memberships.c.dataset_id).where(
            memberships.c.workspace_id == workspace_id,
            memberships.c.dataset_id == dataset_id,
        )).first()
        if exists is None:
            connection.execute(insert(memberships).values(
                workspace_id=workspace_id, dataset_id=dataset_id, added_at=func.now()
            ))
    return get_workspace(workspace_id)


def remove_dataset(workspace_id: str, dataset_id: str):
    with get_engine().begin() as connection:
        workspaces, memberships, registry = _workspace_tables(connection)
        if connection.execute(select(workspaces.c.id).where(workspaces.c.id == workspace_id)).first() is None:
            raise LookupError("Workspace was not found.")
        connection.execute(delete(memberships).where(
            memberships.c.workspace_id == workspace_id,
            memberships.c.dataset_id == dataset_id,
        ))
    return get_workspace(workspace_id)
