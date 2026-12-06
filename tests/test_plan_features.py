import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.plan_features import (  # noqa: E402
    FEATURE_NAMES,
    extract_actuals,
    extract_features,
    iter_node_actuals,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_feature_ordering_matches_constant():
    features = extract_features(_load("seq_scan_filter.json"))
    assert list(features.keys()) == FEATURE_NAMES


def test_seq_scan_filter_fixture():
    f = extract_features(_load("seq_scan_filter.json"))
    assert f["total_cost"] == 1193.0
    assert f["startup_cost"] == 0.0
    assert f["plan_rows"] == 6680
    assert f["plan_width"] == 43
    assert f["seq_scan_count"] == 1
    assert f["index_scan_count"] == 0
    assert f["node_count"] == 1
    assert f["plan_depth"] == 1
    assert f["scan_rows_sum"] == 6680
    assert f["max_scan_rows"] == 6680


def test_pk_index_scan_fixture():
    f = extract_features(_load("pk_index_scan.json"))
    assert f["total_cost"] == 8.44
    assert f["plan_rows"] == 1
    assert f["index_scan_count"] == 1
    assert f["seq_scan_count"] == 0
    assert f["node_count"] == 1
    assert f["plan_depth"] == 1
    assert f["scan_rows_sum"] == 1


def test_hash_join_fixture():
    f = extract_features(_load("hash_join.json"))
    assert f["total_cost"] == 18942.59
    assert f["plan_rows"] == 301150
    assert f["hash_join_count"] == 1
    assert f["join_count"] == 1
    assert f["seq_scan_count"] == 2
    assert f["node_count"] == 4
    assert f["plan_depth"] == 3
    assert f["scan_rows_sum"] == 351150
    assert f["max_scan_rows"] == 301150


def test_nested_loop_fixture():
    f = extract_features(_load("nested_loop.json"))
    assert f["nested_loop_count"] == 1
    assert f["join_count"] == 1
    assert f["index_scan_count"] == 2
    assert f["node_count"] == 3
    assert f["plan_depth"] == 2
    assert f["scan_rows_sum"] == 4
    assert f["max_scan_rows"] == 3


def test_sort_limit_fixture():
    f = extract_features(_load("sort_limit.json"))
    assert f["limit_count"] == 1
    assert f["sort_count"] == 1
    assert f["seq_scan_count"] == 1
    assert f["node_count"] == 3
    assert f["plan_depth"] == 3
    assert f["scan_rows_sum"] == 1036


def test_aggregate_fixture():
    f = extract_features(_load("aggregate.json"))
    assert f["aggregate_count"] == 2
    assert f["gather_count"] == 1
    assert f["sort_count"] == 1
    assert f["seq_scan_count"] == 1
    assert f["node_count"] == 5
    assert f["plan_depth"] == 5
    assert f["scan_rows_sum"] == 69218


def test_gather_plan_fixture():
    f = extract_features(_load("gather_plan.json"))
    assert f["gather_count"] == 1
    assert f["seq_scan_count"] == 1
    assert f["node_count"] == 2
    assert f["plan_depth"] == 2
    assert f["scan_rows_sum"] == 17


def test_explain_analyze_fixture_and_actuals():
    plan = _load("explain_analyze.json")
    f = extract_features(plan)
    assert f["nested_loop_count"] == 1
    assert f["bitmap_scan_count"] == 1
    assert f["index_scan_count"] == 1
    assert f["node_count"] == 4
    assert f["plan_depth"] == 3
    assert f["scan_rows_sum"] == 64
    assert f["max_scan_rows"] == 63

    actuals = extract_actuals(plan)
    assert actuals["execution_time_ms"] == 46.883
    assert actuals["planning_time_ms"] == 0.831
    assert actuals["actual_rows"] == 60
    assert actuals["shared_hit_blocks"] == 257
    assert actuals["shared_read_blocks"] == 0

    rows = list(iter_node_actuals(plan))
    assert len(rows) == 4
    inner_scan = rows[3]
    assert inner_scan[0]["Index Name"] == "customers_pkey"
    assert inner_scan[1] == 1.0
    assert inner_scan[2] == 60.0


def test_extract_features_ignores_actual_keys():
    plan = _load("explain_analyze.json")
    stripped = json.loads(json.dumps(plan))
    stripped.pop("Execution Time", None)
    stripped.pop("Planning Time", None)
    stripped.pop("Planning", None)

    def _strip_actuals(node):
        for k in list(node.keys()):
            if k.startswith("Actual ") or "Blocks" in k:
                del node[k]
        for child in node.get("Plans", []):
            _strip_actuals(child)

    _strip_actuals(stripped["Plan"])
    assert extract_features(plan) == extract_features(stripped)
