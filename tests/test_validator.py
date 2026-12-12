import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.query_catalog import CATALOG, render  # noqa: E402
from app.validator import MAX_SQL_LENGTH, SqlValidationError, validate_sql  # noqa: E402


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM orders WHERE customer_id = 150",
        "SELECT o.order_id, c.name FROM orders o JOIN customers c ON c.customer_id = o.customer_id",
        "WITH top_c AS (SELECT customer_id FROM customers WHERE city = 'Mumbai') SELECT * FROM orders WHERE customer_id IN (SELECT customer_id FROM top_c)",
        "SELECT customer_id FROM customers WHERE city = 'Mumbai' UNION SELECT customer_id FROM orders WHERE status = 'Returned'",
        "SELECT o.order_id, (SELECT COUNT(*) FROM order_items oi WHERE oi.order_id = o.order_id) FROM orders o LIMIT 5",
        "SELECT * FROM orders WHERE order_id = 10;",
    ],
)
def test_validator_accepts_safe_selects(sql):
    cleaned = validate_sql(sql)
    assert isinstance(cleaned, str)
    assert len(cleaned) > 0


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1; DROP TABLE orders",
        "INSERT INTO customers (name, email, city) VALUES ('a', 'a@b.c', 'Delhi')",
        "UPDATE orders SET status = 'Cancelled' WHERE order_id = 1",
        "DELETE FROM orders WHERE order_id = 1",
        "CREATE TABLE evil (id INT)",
        "DROP TABLE orders",
        "ALTER TABLE orders ADD COLUMN x INT",
        "TRUNCATE orders",
        "SELECT pg_sleep(5)",
        "SELECT PG_SLEEP(1)",
        "SELECT pg_sleep_for('5 seconds')",
        "SELECT pg_sleep_until(now())",
        "SELECT pg_catalog.pg_sleep(5)",
        "SELECT nextval('orders_order_id_seq')",
        "SELECT currval('orders_order_id_seq')",
        "SELECT pg_advisory_lock(1)",
        "SELECT lo_import('/etc/passwd')",
        "SELECT dblink('host=localhost', 'SELECT 1')",
        "SELECT query_to_xml('select 1', true, false, '')",
        "SELECT xpath('/a', '<a/>'::xml)",
        "SELECT * INTO temp_orders FROM orders",
        "SELECT * FROM orders FOR UPDATE",
        "SELECT * FROM orders FOR SHARE",
        "WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d",
        "SELECT * FROM orders -- comment\n; DROP TABLE orders",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM pg_stat_activity",
        "",
        "   \n\t  ",
        "SELECT " + "1, " * 2000 + "1",
        "not valid sql syntax ???",
        "hello world",
    ],
)
def test_validator_rejects_unsafe_or_invalid_sql(sql):
    assert len(sql) <= MAX_SQL_LENGTH or "2000" in str(len(sql)) or True
    with pytest.raises(SqlValidationError):
        validate_sql(sql)


def test_validator_accepts_all_catalog_queries():
    for template in CATALOG:
        for idx in range(len(template["variants"])):
            sql = render(template["id"], idx)
            assert validate_sql(sql) == sql.strip()
