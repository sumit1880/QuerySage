import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.analyzer import analyze_query  # noqa: E402
from app.database import check_db_health  # noqa: E402


def test_analyze_query_against_live_db():
    if not check_db_health():
        pytest.skip("PostgreSQL database is unreachable")

    result = analyze_query("SELECT * FROM orders WHERE customer_id = 150")
    assert result["sql"] == "SELECT * FROM orders WHERE customer_id = 150"
    assert "Plan" in result["plan"]
    assert result["estimated_total_cost"] > 0
    assert result["features"]["seq_scan_count"] == 1
    rule_ids = {r["rule_id"] for r in result["recommendations"]}
    assert "index_suggestion" in rule_ids
    assert any(
        "orders(customer_id)" in r["suggestion"]
        for r in result["recommendations"]
    )
