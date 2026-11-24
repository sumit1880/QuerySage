import psycopg
from app.config import settings


def get_connection() -> psycopg.Connection:
    return psycopg.connect(
        settings.database_url,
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
