import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

MAX_SQL_LENGTH = 5000

FORBIDDEN_NODES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.TruncateTable,
    exp.Copy,
    exp.Grant,
    exp.Revoke,
    exp.Set,
    exp.Command,
    exp.Commit,
    exp.Rollback,
    exp.Transaction,
    exp.Use,
    exp.Lock,
)

FORBIDDEN_FUNCTION_PREFIXES = (
    "pg_sleep",
    "pg_advisory",
    "pg_try_advisory",
    "pg_read",
    "pg_ls",
    "pg_terminate",
    "pg_cancel",
    "pg_stat_reset",
    "lo_",
    "dblink",
    "query_to_xml",
    "table_to_xml",
    "cursor_to_xml",
    "database_to_xml",
    "schema_to_xml",
    "xpath",
)

FORBIDDEN_FUNCTIONS = {
    "pg_reload_conf",
    "pg_rotate_logfile",
    "pg_switch_wal",
    "pg_notify",
    "set_config",
    "nextval",
    "setval",
    "currval",
    "lastval",
    "xmltable",
}

ALLOWED_PG_FUNCTIONS: set[str] = set()

FORBIDDEN_SCHEMAS = {"pg_catalog", "information_schema"}


class SqlValidationError(ValueError):
    pass


def _func_name(node: exp.Func) -> str:
    if isinstance(node, exp.Anonymous):
        return (node.name or "").lower()
    return (getattr(node, "name", None) or node.sql_name() or "").lower()


def _is_forbidden_function(fname: str) -> bool:
    if fname in FORBIDDEN_FUNCTIONS:
        return True
    if any(fname.startswith(prefix) for prefix in FORBIDDEN_FUNCTION_PREFIXES):
        return True
    if fname.startswith("pg_") and fname not in ALLOWED_PG_FUNCTIONS:
        return True
    return False


def validate_sql(sql: str) -> str:
    # First line of defense; actual enforcement relies on the read-only role,
    # read-only transactions, and statement_timeout.
    if not isinstance(sql, str):
        raise SqlValidationError("SQL must be a string.")

    cleaned = sql.strip()
    if not cleaned:
        raise SqlValidationError("SQL query cannot be empty.")
    if len(cleaned) > MAX_SQL_LENGTH:
        raise SqlValidationError(
            f"SQL query exceeds maximum length of {MAX_SQL_LENGTH} characters."
        )

    try:
        parsed = sqlglot.parse(cleaned, read="postgres")
    except ParseError as exc:
        raise SqlValidationError(f"Invalid SQL syntax: {exc}") from exc

    statements = [stmt for stmt in parsed if stmt is not None]
    if len(statements) != 1:
        raise SqlValidationError("Exactly one SQL statement is allowed.")

    root = statements[0]
    if not isinstance(root, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise SqlValidationError("Only SELECT queries are allowed.")

    for node in root.walk():
        if isinstance(node, FORBIDDEN_NODES):
            raise SqlValidationError(
                f"Disallowed SQL operation: {type(node).__name__}."
            )
        if isinstance(node, exp.Select) and node.args.get("into") is not None:
            raise SqlValidationError("SELECT INTO is not allowed.")
        if isinstance(node, exp.Func):
            fname = _func_name(node)
            if _is_forbidden_function(fname):
                raise SqlValidationError(f"Disallowed function: {fname}.")
        if isinstance(node, exp.Table):
            schema = (node.db or "").lower()
            table = (node.name or "").lower()
            if schema in FORBIDDEN_SCHEMAS:
                raise SqlValidationError(f"Access to schema {schema} is not allowed.")
            if table.startswith("pg_"):
                raise SqlValidationError(f"Access to system table {table} is not allowed.")
        if isinstance(node, exp.Dot):
            left = (node.this.name if isinstance(node.this, exp.Identifier) else str(node.this)).lower()
            if left in FORBIDDEN_SCHEMAS:
                raise SqlValidationError(f"Access to schema {left} is not allowed.")

    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()
    return cleaned
