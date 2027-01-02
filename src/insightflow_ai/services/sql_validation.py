"""Conservative validation for model-generated PostgreSQL SQL drafts."""

from sqlglot import exp, parse
from sqlglot.errors import ParseError


FORBIDDEN_NODES = (
    exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Alter,
    exp.TruncateTable, exp.Merge, exp.Command,
)


def validate_sql_draft(sql: str, datasets: list[dict]) -> dict:
    """Validate one read-only query against the selected workspace's schema.

    This is an application-level guardrail, not a database security boundary.
    """
    errors: list[str] = []
    if not sql or not sql.strip():
        return {"status": "not_applicable", "errors": ["No SQL was generated."]}

    try:
        statements = parse(sql, read="postgres")
    except ParseError as exc:
        return {"status": "rejected", "errors": [f"SQL syntax could not be parsed: {exc.errors[0].get('description', 'invalid syntax') if exc.errors else 'invalid syntax'}."]}

    statements = [statement for statement in statements if statement is not None]
    if len(statements) != 1:
        return {"status": "rejected", "errors": ["Only one SQL statement is allowed."]}

    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        return {"status": "rejected", "errors": ["Only a SELECT query is allowed."]}

    if tree.args.get("into") is not None:
        return {"status": "rejected", "errors": ["SELECT INTO is not allowed because it creates a database object."]}

    forbidden = [node for node in tree.walk() if isinstance(node, FORBIDDEN_NODES)]
    if forbidden:
        return {"status": "rejected", "errors": [f"Prohibited SQL operation: {type(forbidden[0]).__name__.upper()}."]}

    schema: dict[str, set[str]] = {}
    for dataset in datasets:
        table = dataset["table_name"].lower()
        schema[table] = {column["database_name"].lower() for column in dataset["columns"]}

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    table_aliases: dict[str, str] = {}
    for table_node in tree.find_all(exp.Table):
        table_name = table_node.name.lower()
        if table_name in cte_names:
            continue
        if table_name not in schema:
            errors.append(f"Table '{table_node.name}' is not part of this workspace.")
            continue
        table_aliases[(table_node.alias or table_node.name).lower()] = table_name

    for column in tree.find_all(exp.Column):
        column_name = column.name.lower()
        qualifier = (column.table or "").lower()
        if not column_name or column_name == "*":
            continue
        if qualifier:
            if qualifier in cte_names:
                continue
            resolved_table = table_aliases.get(qualifier)
            if resolved_table is None:
                errors.append(f"Column qualifier '{column.table}' does not match a known table or alias.")
            elif column_name not in schema[resolved_table]:
                errors.append(f"Column '{column.name}' does not exist in table '{resolved_table}'.")
        elif not any(column_name in columns for columns in schema.values()):
            errors.append(f"Column '{column.name}' does not exist in this workspace.")

    unique_errors = list(dict.fromkeys(errors))
    return {
        "status": "rejected" if unique_errors else "passed",
        "errors": unique_errors,
    }
