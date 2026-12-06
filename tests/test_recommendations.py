import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.recommendations import (  # noqa: E402
    analyze_plan,
    detect_expensive_sorts,
    detect_join_issues,
    detect_large_results,
    detect_row_mismatch,
    detect_sequential_scans,
    generate_index_suggestions,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

DEFAULT_STATS = {
    "customers": 50_000,
    "products": 10_000,
    "orders": 500_000,
    "order_items": 1_250_000,
}

PK_INDEXES = {
    "customers": [["customer_id"]],
    "products": [["product_id"]],
    "orders": [["order_id"]],
    "order_items": [["item_id"]],
}


def _load(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_selective_seq_scan_gives_index_suggestion():
    plan = _load("gather_plan.json")
    recs = analyze_plan(plan, DEFAULT_STATS, PK_INDEXES)
    index_recs = [r for r in recs if r.rule_id == "index_suggestion"]
    assert len(index_recs) == 1
    assert "orders(customer_id)" in index_recs[0].suggestion
    assert index_recs[0].evidence["columns"] == ["customer_id"]


def test_non_selective_seq_scan_gives_no_seq_scan_recommendation():
    plan = _load("hash_join.json")
    seq_recs = detect_sequential_scans(plan, DEFAULT_STATS)
    assert seq_recs == []
    idx_recs = generate_index_suggestions(plan, DEFAULT_STATS, PK_INDEXES)
    assert idx_recs == []


def test_pk_lookup_gives_no_recommendations():
    plan = _load("pk_index_scan.json")
    recs = analyze_plan(plan, DEFAULT_STATS, PK_INDEXES)
    assert recs == []


def test_existing_index_suppresses_suggestion():
    plan = _load("gather_plan.json")
    indexes_with_customer_id = {
        **PK_INDEXES,
        "orders": [["order_id"], ["customer_id"]],
    }
    recs = generate_index_suggestions(plan, DEFAULT_STATS, indexes_with_customer_id)
    assert recs == []


def test_row_mismatch_detected_on_analyze_fixture():
    plan = _load("explain_analyze.json")
    # Simulate stale stats on inner index scan (est=1, actual_total=60 -> 60x, below 1000 min actual).
    assert detect_row_mismatch(plan) == []

    # Inject a realistic >=1000 actual row mismatch on the outer scan to verify threshold.
    modified = json.loads(json.dumps(plan))
    modified["Plan"]["Actual Rows"] = 2500
    modified["Plan"]["Plan Rows"] = 63
    recs = detect_row_mismatch(modified)
    assert len(recs) == 1
    assert recs[0].rule_id == "row_estimate_mismatch"
    assert recs[0].evidence["estimated_rows"] == 63
    assert recs[0].evidence["actual_rows"] == 2500


def test_expensive_sort_and_large_result_and_join_rules():
    large_plan = _load("hash_join.json")
    large_recs = detect_large_results(large_plan)
    assert len(large_recs) == 1
    assert large_recs[0].rule_id == "large_result_set"

    sort_plan = {
        "Plan": {
            "Node Type": "Limit",
            "Plan Rows": 10,
            "Plans": [
                {
                    "Node Type": "Sort",
                    "Plan Rows": 100_000,
                    "Sort Key": ["order_date DESC"],
                    "Plans": [
                        {
                            "Node Type": "Seq Scan",
                            "Relation Name": "orders",
                            "Plan Rows": 500_000,
                        }
                    ],
                }
            ],
        }
    }
    sort_recs = detect_expensive_sorts(sort_plan)
    assert len(sort_recs) == 1
    assert "Top-N" in sort_recs[0].issue

    nl_seq_plan = {
        "Plan": {
            "Node Type": "Nested Loop",
            "Join Filter": "(oi.order_id = o.order_id)",
            "Plans": [
                {"Node Type": "Index Scan", "Relation Name": "orders", "Alias": "o", "Plan Rows": 200},
                {"Node Type": "Seq Scan", "Relation Name": "order_items", "Alias": "oi", "Plan Rows": 1250000},
            ],
        }
    }
    join_recs = detect_join_issues(nl_seq_plan)
    assert len(join_recs) == 1
    assert join_recs[0].rule_id == "nested_loop_issue"
    nl_idx = generate_index_suggestions(nl_seq_plan, DEFAULT_STATS, PK_INDEXES)
    assert len(nl_idx) == 1
    assert "order_items(order_id)" in nl_idx[0].suggestion
