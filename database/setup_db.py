import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg import sql

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ENV_FILE = ROOT / "backend" / ".env"

DB_NAME = "querysage"
RO_USER = "qs_readonly"


def load_env_file() -> None:
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def admin_url_for(dbname: str) -> str:
    raw = os.environ.get("ADMIN_DATABASE_URL", "")
    if not raw:
        raise RuntimeError("ADMIN_DATABASE_URL is not set")
    parsed = urlparse(raw)
    return parsed._replace(path=f"/{dbname}").geturl()


def readonly_password() -> str:
    pw = os.environ.get("QS_READONLY_PASSWORD", "")
    if pw:
        return pw
    ro_url = os.environ.get("DATABASE_URL", "")
    if ro_url:
        parsed = urlparse(ro_url)
        if parsed.password:
            return parsed.password
    raise RuntimeError("QS_READONLY_PASSWORD or DATABASE_URL password must be set")


def ensure_database() -> None:
    with psycopg.connect(admin_url_for("postgres"), autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (DB_NAME,),
        ).fetchone()
        if not exists:
            conn.execute(
                sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DB_NAME))
            )
            print(f"Created database {DB_NAME}")
        else:
            print(f"Database {DB_NAME} already exists")


def ensure_readonly_role(conn: psycopg.Connection, timeout_ms: int) -> None:
    ro_pass = readonly_password()
    exists = conn.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s",
        (RO_USER,),
    ).fetchone()
    if not exists:
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(RO_USER),
                sql.Literal(ro_pass),
            )
        )
        print(f"Created role {RO_USER}")
    else:
        conn.execute(
            sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
                sql.Identifier(RO_USER),
                sql.Literal(ro_pass),
            )
        )
        print(f"Updated role {RO_USER}")

    conn.execute(
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
            sql.Identifier(DB_NAME),
            sql.Identifier(RO_USER),
        )
    )
    conn.execute(
        sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
            sql.Identifier(RO_USER)
        )
    )
    conn.execute(
        sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(
            sql.Identifier(RO_USER)
        )
    )
    conn.execute(
        sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(
            sql.Identifier(RO_USER)
        )
    )
    conn.execute(
        sql.SQL("ALTER ROLE {} SET statement_timeout = {}").format(
            sql.Identifier(RO_USER),
            sql.Literal(str(timeout_ms)),
        )
    )


def tables_have_data(conn: psycopg.Connection) -> bool:
    row = conn.execute("SELECT EXISTS (SELECT 1 FROM customers LIMIT 1)").fetchone()
    return bool(row and row[0])


def main() -> None:
    load_env_file()
    timeout_ms = int(os.environ.get("STATEMENT_TIMEOUT_MS", "30000"))

    ensure_database()

    with psycopg.connect(admin_url_for(DB_NAME), autocommit=True) as conn:
        schema_sql = (HERE / "schema.sql").read_text(encoding="utf-8")
        conn.execute(schema_sql)
        print("Applied schema.sql")

        if tables_have_data(conn):
            print("Database already seeded, skipping seed.sql")
        else:
            seed_sql = (HERE / "seed.sql").read_text(encoding="utf-8")
            if seed_sql.strip() and not seed_sql.strip().startswith("-- placeholder"):
                conn.execute(seed_sql)
                print("Applied seed.sql")

        ensure_readonly_role(conn, timeout_ms)

        for table in ("customers", "products", "orders", "order_items"):
            conn.execute(sql.SQL("VACUUM ANALYZE {}").format(sql.Identifier(table)))
            print(f"VACUUM ANALYZE {table} complete")


if __name__ == "__main__":
    main()
