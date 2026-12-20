from typing import Any

import psycopg
from psycopg import errors as pg_errors

from app.database import get_connection
from app.validator import validate_sql


class ExplainError(Exception):
    pass


class ExplainTimeoutError(ExplainError):
    pass


class ExplainExecutionError(ExplainError):
    pass


def _execute_explain(
    sql: str,
    analyze: bool,
    timeout_ms: int | None = None,
) -> dict[str, Any]:
    cleaned = validate_sql(sql)
    prefix = (
        "EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) "
        if analyze
        else "EXPLAIN (FORMAT JSON) "
    )
    try:
        with get_connection(read_only=True, timeout_ms=timeout_ms) as conn:
            with conn.cursor() as cur:
                cur.execute(prefix + cleaned)
                row = cur.fetchone()
    except pg_errors.QueryCanceled as exc:
        raise ExplainTimeoutError(
            "Query timed out while running EXPLAIN."
        ) from exc
    except psycopg.OperationalError as exc:
        raise ExplainExecutionError(
            "Database is unreachable."
        ) from exc
    except pg_errors.DatabaseError as exc:
        detail = exc.diag.message_primary or "Query could not be explained."
        raise ExplainExecutionError(f"Database error: {detail}") from exc

    if not row or not row[0]:
        raise ExplainExecutionError("PostgreSQL returned an empty EXPLAIN result.")
    return row[0][0]


def run_explain(sql: str, timeout_ms: int | None = None) -> dict[str, Any]:
    return _execute_explain(sql, analyze=False, timeout_ms=timeout_ms)


def run_explain_analyze(sql: str, timeout_ms: int | None = None) -> dict[str, Any]:
    return _execute_explain(sql, analyze=True, timeout_ms=timeout_ms)


def get_table_stats(table_names: list[str]) -> dict[str, int]:
    unique_names = sorted({name for name in table_names if name})
    if not unique_names:
        return {}
    query = """
        SELECT c.relname, GREATEST(c.reltuples::bigint, 0)
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relkind IN ('r', 'p')
          AND c.relname = ANY(%s)
    """
    try:
        with get_connection(read_only=True) as conn:
            with conn.cursor() as cur:
                cur.execute(query, (unique_names,))
                return {name: int(rows) for name, rows in cur.fetchall()}
    except psycopg.Error as exc:
        raise ExplainExecutionError("Failed to load table statistics.") from exc


def get_existing_indexes(table_names: list[str]) -> dict[str, list[list[str]]]:
    unique_names = sorted({name for name in table_names if name})
    if not unique_names:
        return {}
    query = """
        SELECT
            t.relname AS table_name,
            ARRAY(
                SELECT a.attname
                FROM unnest(ix.indkey) WITH ORDINALITY AS k(attnum, ord)
                JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.attnum
                WHERE k.ord <= ix.indnkeyatts
                ORDER BY k.ord
            ) AS columns
        FROM pg_index ix
        JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE n.nspname = 'public'
          AND t.relname = ANY(%s)
          AND ix.indisvalid
        ORDER BY t.relname, ix.indexrelid
    """
    indexes: dict[str, list[list[str]]] = {name: [] for name in unique_names}
    try:
        with get_connection(read_only=True) as conn:
            with conn.cursor() as cur:
                cur.execute(query, (unique_names,))
                for table_name, cols in cur.fetchall():
                    if cols:
                        indexes.setdefault(table_name, []).append(list(cols))
                return indexes
    except psycopg.Error as exc:
        raise ExplainExecutionError("Failed to load index metadata.") from exc
