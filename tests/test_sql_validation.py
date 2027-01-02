"""Tests for generated SQL draft validation."""

from insightflow_ai.services.sql_validation import validate_sql_draft


WORKSPACE = [{
    "table_name": "dataset_iris",
    "columns": [
        {"database_name": "species"},
        {"database_name": "sepal_length"},
        {"database_name": "petal_length"},
    ],
}]


def test_accepts_select_using_workspace_columns():
    result = validate_sql_draft(
        "SELECT species, AVG(sepal_length::numeric) FROM dataset_iris GROUP BY species",
        WORKSPACE,
    )
    assert result["status"] == "passed"
    assert result["errors"] == []


def test_rejects_delete():
    result = validate_sql_draft("DELETE FROM dataset_iris", WORKSPACE)
    assert result["status"] == "rejected"


def test_rejects_unknown_table():
    result = validate_sql_draft("SELECT * FROM payroll", WORKSPACE)
    assert result["status"] == "rejected"
    assert any("payroll" in error for error in result["errors"])


def test_rejects_unknown_column():
    result = validate_sql_draft("SELECT salary FROM dataset_iris", WORKSPACE)
    assert result["status"] == "rejected"
    assert any("salary" in error for error in result["errors"])


def test_rejects_multiple_statements():
    result = validate_sql_draft("SELECT species FROM dataset_iris; SELECT 1", WORKSPACE)
    assert result["status"] == "rejected"


def test_rejects_select_into():
    result = validate_sql_draft("SELECT species INTO new_table FROM dataset_iris", WORKSPACE)
    assert result["status"] == "rejected"
