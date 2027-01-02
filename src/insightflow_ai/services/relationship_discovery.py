"""Discover likely foreign-key relationships across imported datasets."""

import re
from itertools import product

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, MetaData, String, Table, delete, func, insert, select

from insightflow_ai.database import get_engine
from insightflow_ai.services.dataset_import import _registry


def _relationship_table(metadata: MetaData, registry: Table) -> Table:
    existing = metadata.tables.get("dataset_relationship_catalog")
    if existing is not None:
        return existing
    return Table(
        "dataset_relationship_catalog", metadata,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("source_dataset_id", String(32), ForeignKey(f"{registry.name}.id", ondelete="CASCADE"), nullable=False),
        Column("source_column", String(63), nullable=False),
        Column("target_dataset_id", String(32), ForeignKey(f"{registry.name}.id", ondelete="CASCADE"), nullable=False),
        Column("target_column", String(63), nullable=False),
        Column("confidence", Float, nullable=False),
        Column("overlap_ratio", Float, nullable=False),
        Column("target_uniqueness", Float, nullable=False),
        Column("matched_values", Integer, nullable=False),
        Column("evidence", String(500), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    )


def _canonical_key(value: str) -> str:
    value = re.sub(r"[^a-z0-9]", "", value.lower())
    if value.endswith("id"):
        value = value[:-2]
    if value.endswith("s") and len(value) > 3:
        value = value[:-1]
    return value


def _compatible_name(source_column: str, target_column: str, target_dataset_name: str) -> bool:
    source_key = _canonical_key(source_column)
    target_key = _canonical_key(target_column)
    dataset_key = _canonical_key(target_dataset_name)
    if source_key and target_key and source_key == target_key:
        return True
    # Common foreign-key convention: customers.customer_id -> customer dataset's id.
    return target_column.lower() == "id" and source_key == dataset_key and bool(dataset_key)


def _sample_values(connection, table: Table, column: str) -> list[str]:
    values = connection.execute(
        select(table.c[column]).where(table.c[column].is_not(None)).limit(1000)
    ).scalars().all()
    return [str(value).strip() for value in values if str(value).strip()]


def discover_relationships(dataset_id: str, candidate_dataset_ids: set[str] | None = None) -> dict:
    """Find likely links from this dataset to every other registered dataset.

    This is a bounded heuristic scan, not proof of a declared database foreign key.
    """
    engine = get_engine()
    metadata = MetaData()
    registry = _registry(metadata)
    relationships = _relationship_table(metadata, registry)
    metadata.create_all(engine)

    with engine.begin() as connection:
        datasets = connection.execute(select(registry)).mappings().all()
        by_id = {item["id"]: dict(item) for item in datasets}
        source = by_id.get(dataset_id)
        if source is None:
            raise LookupError("Dataset was not found.")

        connection.execute(delete(relationships).where(
            relationships.c.source_dataset_id == dataset_id
        ))
        discovered = []
        source_table = Table(source["table_name"], MetaData(), autoload_with=connection)

        for target in datasets:
            if target["id"] == dataset_id:
                continue
            if candidate_dataset_ids is not None and target["id"] not in candidate_dataset_ids:
                continue
            target_table = Table(target["table_name"], MetaData(), autoload_with=connection)
            for source_mapping, target_mapping in product(source["columns"], target["columns"]):
                source_col = source_mapping["database"]
                target_col = target_mapping["database"]
                if not _compatible_name(source_col, target_col, target["name"]):
                    continue
                source_values = _sample_values(connection, source_table, source_col)
                target_values = _sample_values(connection, target_table, target_col)
                if not source_values or not target_values:
                    continue

                source_set, target_set = set(source_values), set(target_values)
                matched = len(source_set & target_set)
                overlap = matched / max(len(source_set), 1)
                uniqueness = len(target_set) / max(len(target_values), 1)
                # Name compatibility is a prerequisite; confidence reflects observed data evidence.
                confidence = round(0.35 + 0.45 * overlap + 0.20 * uniqueness, 3)
                if matched == 0 or overlap < 0.5 or uniqueness < 0.8:
                    continue

                evidence = (
                    f"Compatible column names; {matched} distinct sampled values matched; "
                    f"{overlap:.0%} source-value coverage; target uniqueness {uniqueness:.0%}."
                )
                row = {
                    "source_dataset_id": dataset_id,
                    "source_column": source_col,
                    "target_dataset_id": target["id"],
                    "target_column": target_col,
                    "confidence": confidence,
                    "overlap_ratio": round(overlap, 4),
                    "target_uniqueness": round(uniqueness, 4),
                    "matched_values": matched,
                    "evidence": evidence,
                }
                connection.execute(insert(relationships).values(**row))
                discovered.append({
                    **row,
                    "source_dataset_name": source["name"],
                    "target_dataset_name": target["name"],
                })

    scanned = sum(1 for item in datasets if item["id"] != dataset_id and (candidate_dataset_ids is None or item["id"] in candidate_dataset_ids))
    return {"dataset_id": dataset_id, "relationships": discovered, "scanned_datasets": scanned}


def discover_workspace_relationships(workspace_id: str) -> dict:
    """Discover candidate joins only among datasets in the selected workspace."""
    from insightflow_ai.services.workspaces import get_workspace

    workspace = get_workspace(workspace_id)
    dataset_ids = {item["id"] for item in workspace["datasets"]}
    if len(dataset_ids) < 2:
        return {"workspace_id": workspace_id, "workspace_name": workspace["name"], "relationships": [], "scanned_datasets": len(dataset_ids), "message": "Add at least two datasets to discover relationships."}

    candidates = []
    seen = set()
    for dataset_id in sorted(dataset_ids):
        result = discover_relationships(dataset_id, candidate_dataset_ids=dataset_ids)
        for item in result["relationships"]:
            left = (item["source_dataset_id"], item["source_column"])
            right = (item["target_dataset_id"], item["target_column"])
            identity = tuple(sorted((left, right)))
            if identity not in seen:
                seen.add(identity)
                candidates.append(item)

    return {"workspace_id": workspace_id, "workspace_name": workspace["name"], "relationships": candidates, "scanned_datasets": len(dataset_ids), "message": None if candidates else "No likely relationships were found among the datasets in this workspace."}
