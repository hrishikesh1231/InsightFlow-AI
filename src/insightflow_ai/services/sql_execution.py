"""Execute validated analytics SQL using a dedicated read-only database role."""

from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlglot import parse_one

from insightflow_ai.config import get_settings


@lru_cache
def get_query_engine() -> Engine:
    settings = get_settings()
    if not settings.query_database_url:
        raise RuntimeError("Query execution is not configured. Set QUERY_DATABASE_URL to a dedicated read-only PostgreSQL connection.")
    return create_engine(settings.query_database_url, pool_pre_ping=True, pool_size=3, max_overflow=0)


def execute_read_only_query(sql: str) -> dict:
    """Run one read-only query with a server timeout and bounded response rows."""
    settings = get_settings()
    max_rows = max(1, min(settings.query_max_rows, 1000))
    timeout_ms = max(500, min(settings.query_statement_timeout_ms, 30000))

    try:
        tree = parse_one(sql, read="postgres")
        # Apply a hard result cap in SQL as well as bounding returned rows.
        existing_limit = tree.args.get("limit")
        if existing_limit is None:
            tree = tree.limit(max_rows + 1)
        else:
            try:
                requested = int(existing_limit.expression.this)
            except (AttributeError, TypeError, ValueError):
                requested = max_rows
            if requested > max_rows:
                tree = tree.limit(max_rows + 1)
        safe_sql = tree.sql(dialect="postgres")

        with get_query_engine().connect() as connection:
            with connection.begin():
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                connection.exec_driver_sql(f"SET LOCAL statement_timeout = '{timeout_ms}ms'")
                connection.exec_driver_sql("SET LOCAL idle_in_transaction_session_timeout = '10000ms'")
                result = connection.execute(text(safe_sql))
                columns = list(result.keys())
                rows = result.mappings().fetchmany(max_rows + 1)
                truncated = len(rows) > max_rows
                rows = rows[:max_rows]
                return {
                    "columns": columns,
                    "rows": [{key: _json_value(value) for key, value in row.items()} for row in rows],
                    "row_count": len(rows),
                    "truncated": truncated,
                    "max_rows": max_rows,
                }
    except SQLAlchemyError as exc:
        raise RuntimeError("The read-only query failed. Check the SQL draft and database permissions.") from exc


def _json_value(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)
