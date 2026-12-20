import math
import statistics
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.benchmark import BENCHMARK_LOCK  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import check_db_health  # noqa: E402
from app.main import app  # noqa: E402
from app.validator import validate_sql  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


def _require_db() -> None:
    if not check_db_health():
        pytest.skip("PostgreSQL database is unreachable")


def _assert_no_secrets(text: str) -> None:
    assert "postgresql://" not in text
    assert "readonly_pass" not in text
    assert "admin_pass" not in text


def test_health_and_examples_and_metrics():
    _require_db()

    health_res = client.get("/health")
    assert health_res.status_code == 200
    h = health_res.json()
    assert h == {"status": "ok", "database": "ok", "model": "ok"}

    ex_res = client.get("/examples")
    assert ex_res.status_code == 200
    items = ex_res.json()
    assert len(items) == 20
    for item in items:
        assert len(item["variants"]) == 3
        for v in item["variants"]:
            assert validate_sql(v["sql"])

    metrics_res = client.get("/model/metrics")
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()
    assert metrics["algorithm"] == "RandomForestRegressor"
    assert "group_kfold_results" in metrics
    assert "holdout" in metrics
    assert metrics["holdout"]["count"] == 10
    assert len(metrics["holdout"]["queries"]) == 10


def test_model_metrics_omits_holdout_when_missing(monkeypatch, tmp_path):
    import app.main as main_mod

    monkeypatch.setattr(main_mod, "_HOLDOUT_PATH", tmp_path / "missing.json")
    res = client.get("/model/metrics")
    assert res.status_code == 200
    assert "holdout" not in res.json()


def test_analyze_happy_path_and_selective_recommendation():
    _require_db()

    res = client.post(
        "/analyze",
        json={"sql": "SELECT * FROM orders WHERE customer_id = 150"},
    )
    assert res.status_code == 200
    data = res.json()
    for key in (
        "query_id",
        "sql",
        "predicted_time_ms",
        "estimated_total_cost",
        "features",
        "plan",
        "recommendations",
        "bottleneck_count",
        "prediction_warning",
        "prediction_note",
    ):
        assert key in data
    assert len(data["query_id"]) == 12
    assert math.isfinite(data["predicted_time_ms"])
    assert data["predicted_time_ms"] >= 0.0
    assert data["bottleneck_count"] == len(data["recommendations"])
    assert data["prediction_warning"] is None
    assert any(
        r["rule_id"] == "index_suggestion" and "orders(customer_id)" in r["suggestion"]
        for r in data["recommendations"]
    )


@pytest.mark.parametrize(
    ("sql", "expected_codes"),
    [
        ("DROP TABLE orders", (400,)),
        ("SELECT pg_sleep(5)", (400,)),
        ("SELECT 1; SELECT 2", (400,)),
        ("", (400, 422)),
        ("SELECT " + "1, " * 2000 + "1", (400, 422)),
    ],
)
def test_analyze_rejects_invalid_queries(sql, expected_codes):
    res = client.post("/analyze", json={"sql": sql})
    assert res.status_code in expected_codes
    _assert_no_secrets(res.text)
    if res.status_code == 400:
        body = res.json()
        assert body["error"]["code"] == "invalid_sql"
        assert body["error"]["message"]


def test_analyze_cross_join_sets_prediction_warning():
    _require_db()

    res = client.post(
        "/analyze",
        json={"sql": "SELECT count(*) FROM order_items a CROSS JOIN order_items b"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["prediction_warning"] is not None
    assert "outside the range" in data["prediction_warning"]


def test_benchmark_happy_path_and_guards(monkeypatch):
    _require_db()

    res = client.post(
        "/benchmark",
        json={"sql": "SELECT customer_id, name, email FROM customers WHERE customer_id = 100"},
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["run_times_ms"]) == 3
    assert data["actual_time_ms"] == round(
        float(statistics.median(data["run_times_ms"])), 3
    )
    expected_err = round(data["predicted_time_ms"] - data["actual_time_ms"], 3)
    assert data["prediction_error_ms"] == expected_err
    assert data["abs_error_ms"] == round(abs(expected_err), 3)
    assert "actual_plan" in data
    assert "runtime_recommendations" in data

    t0 = time.perf_counter()
    expensive_res = client.post(
        "/benchmark",
        json={"sql": "SELECT count(*) FROM order_items a CROSS JOIN order_items b"},
    )
    elapsed = time.perf_counter() - t0
    assert expensive_res.status_code == 422
    assert expensive_res.json()["error"]["code"] == "too_expensive"
    assert elapsed < 1.0
    _assert_no_secrets(expensive_res.text)

    assert BENCHMARK_LOCK.acquire(blocking=False)
    try:
        busy_res = client.post("/benchmark", json={"sql": "SELECT 1"})
        assert busy_res.status_code == 429
        assert busy_res.json()["error"]["code"] == "benchmark_busy"
        _assert_no_secrets(busy_res.text)
    finally:
        BENCHMARK_LOCK.release()

    monkeypatch.setattr(settings, "benchmark_timeout_ms", 5)
    timeout_res = client.post(
        "/benchmark",
        json={"sql": "SELECT COUNT(*) FROM orders o JOIN order_items oi ON oi.order_id = o.order_id"},
    )
    assert timeout_res.status_code == 408
    assert timeout_res.json()["error"]["code"] == "query_timeout"
    _assert_no_secrets(timeout_res.text)
