import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.recommendations import (  # noqa: E402
    SEQ_SCAN_SELECTIVITY_THRESHOLD,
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


def test_selective_seq_scan_merges_duplicate_and_marks_parallel():
    plan = _load("gather_plan.json")
    recs = analyze_plan(plan, DEFAULT_STATS, PK_INDEXES)
    assert len(recs) == 1
    rec = recs[0]
    assert rec.rule_id == "index_suggestion"
    assert rec.severity == "high"
    assert "orders(customer_id)" in rec.suggestion
    assert rec.evidence["columns"] == ["customer_id"]
    assert rec.evidence["parallel"] is True


def test_generic_seq_scan_kept_when_no_index_derived():
    plan = {
        "Plan": {
            "Node Type": "Seq Scan",
            "Relation Name": "orders",
            "Plan Rows": 100,
            "Total Cost": 10000.0,
            "Filter": "((customer_id = 150) OR (customer_id = 151))",
        }
    }
    recs = analyze_plan(plan, DEFAULT_STATS, PK_INDEXES)
    assert len(recs) == 1
    assert recs[0].rule_id == "sequential_scan"


def test_selectivity_threshold_and_severity_tiers():
    assert SEQ_SCAN_SELECTIVITY_THRESHOLD == 0.05

    # seq_scan_filter.json is ~13.36% (6680 / 50000), above the 5% threshold.
    customers_plan = _load("seq_scan_filter.json")
    assert analyze_plan(customers_plan, DEFAULT_STATS, PK_INDEXES) == []

    def _scan_plan(rows: int) -> dict:
        return {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "orders",
                "Plan Rows": rows,
                "Total Cost": 10000.0,
                "Filter": "(status = 'Returned'::text)",
            }
        }

    # <0.1% on 500k -> high; 0.1-1% -> medium; 1-5% -> low.
    assert analyze_plan(_scan_plan(200), DEFAULT_STATS, PK_INDEXES)[0].severity == "high"
    assert analyze_plan(_scan_plan(2000), DEFAULT_STATS, PK_INDEXES)[0].severity == "medium"
    assert analyze_plan(_scan_plan(15000), DEFAULT_STATS, PK_INDEXES)[0].severity == "low"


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


def test_correlated_subquery_q10_fixture_and_param_filter():
    plan = _load("correlated_subquery.json")
    recs = analyze_plan(plan, DEFAULT_STATS, PK_INDEXES)
    assert len(recs) == 1
    rec = recs[0]
    assert rec.rule_id == "index_suggestion"
    assert rec.evidence["relation"] == "orders"
    assert rec.evidence["columns"] == ["customer_id"]
    assert rec.evidence["inside_subplan"] is True
    assert "per outer row" in rec.evidence["execution_note"]

    param_plan = {
        "Plan": {
            "Node Type": "Seq Scan",
            "Parent Relationship": "SubPlan",
            "Relation Name": "orders",
            "Plan Rows": 40,
            "Total Cost": 10000.0,
            "Filter": "(customer_id = $0)",
        }
    }
    param_recs = analyze_plan(param_plan, DEFAULT_STATS, PK_INDEXES)
    assert len(param_recs) == 1
    assert param_recs[0].evidence["columns"] == ["customer_id"]
    assert param_recs[0].evidence["inside_subplan"] is True


def test_nested_loop_suppressed_when_inner_has_index_suggestion():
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
    recs = analyze_plan(nl_seq_plan, DEFAULT_STATS, PK_INDEXES)
    rule_ids = [r.rule_id for r in recs]
    assert "index_suggestion" in rule_ids
    assert "nested_loop_issue" not in rule_ids

    # Without a parseable join filter, nested_loop_issue is kept.
    nl_unparseable = {
        "Plan": {
            "Node Type": "Nested Loop",
            "Join Filter": "(oi.order_id + 1 = o.order_id)",
            "Plans": [
                {"Node Type": "Index Scan", "Relation Name": "orders", "Alias": "o", "Plan Rows": 200},
                {"Node Type": "Seq Scan", "Relation Name": "order_items", "Alias": "oi", "Plan Rows": 1250000},
            ],
        }
    }
    recs_fallback = analyze_plan(nl_unparseable, DEFAULT_STATS, PK_INDEXES)
    assert [r.rule_id for r in recs_fallback] == ["nested_loop_issue"]


def test_row_mismatch_detected_on_analyze_fixture():
    plan = _load("explain_analyze.json")
    assert detect_row_mismatch(plan) == []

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

    nl_large_outer = {
        "Plan": {
            "Node Type": "Nested Loop",
            "Plans": [
                {"Node Type": "Index Scan", "Relation Name": "orders", "Plan Rows": 2000},
                {"Node Type": "Index Scan", "Relation Name": "customers", "Plan Rows": 1},
            ],
        }
    }
    join_recs = detect_join_issues(nl_large_outer)
    assert len(join_recs) == 1
    assert join_recs[0].rule_id == "nested_loop_issue"
