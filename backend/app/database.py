import psycopg
from app.config import settings


def get_connection(
    read_only: bool = True,
    timeout_ms: int | None = None,
) -> psycopg.Connection:
    effective_timeout = (
        settings.statement_timeout_ms if timeout_ms is None else int(timeout_ms)
    )
    opts = f"-c statement_timeout={effective_timeout}"
    if read_only:
        opts = f"-c default_transaction_read_only=on {opts}"
    return psycopg.connect(
        settings.database_url,
        connect_timeout=5,
        options=opts,
        autocommit=True,
    )


def check_db_health() -> bool:
    try:
        with psycopg.connect(
            settings.database_url,
            connect_timeout=3,
            autocommit=True,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                return cur.fetchone() == (1,)
    except Exception:
        return False
