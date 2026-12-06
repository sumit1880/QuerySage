from collections.abc import Iterator
from typing import Any

FEATURE_NAMES: list[str] = [
    "total_cost",
    "startup_cost",
    "plan_rows",
    "plan_width",
    "seq_scan_count",
    "index_scan_count",
    "bitmap_scan_count",
    "join_count",
    "nested_loop_count",
    "hash_join_count",
    "merge_join_count",
    "sort_count",
    "aggregate_count",
    "node_count",
    "plan_depth",
    "scan_rows_sum",
    "max_scan_rows",
    "limit_count",
    "gather_count",
    "subplan_count",
]

SCAN_NODE_TYPES = {
    "Seq Scan",
    "Index Scan",
    "Index Only Scan",
    "Bitmap Heap Scan",
    "Tid Scan",
    "Function Scan",
    "Values Scan",
    "CTE Scan",
    "Subquery Scan",
}


def walk_nodes(
    plan: dict[str, Any],
) -> Iterator[tuple[dict[str, Any], int, dict[str, Any] | None]]:
    root = plan.get("Plan")
    if not isinstance(root, dict):
        return

    def _walk(
        node: dict[str, Any],
        depth: int,
        parent: dict[str, Any] | None,
    ) -> Iterator[tuple[dict[str, Any], int, dict[str, Any] | None]]:
        yield node, depth, parent
        for child in node.get("Plans", ()):
            yield from _walk(child, depth + 1, node)

    yield from _walk(root, 1, None)


def extract_features(plan: dict[str, Any]) -> dict[str, float | int]:
    root = plan.get("Plan", {})
    counts = {name: 0 for name in FEATURE_NAMES}
    scan_rows: list[int] = []

    for node, depth, _parent in walk_nodes(plan):
        counts["node_count"] += 1
        if depth > counts["plan_depth"]:
            counts["plan_depth"] = depth

        node_type = node.get("Node Type", "")
        if node_type == "Seq Scan":
            counts["seq_scan_count"] += 1
        elif node_type in ("Index Scan", "Index Only Scan"):
            counts["index_scan_count"] += 1
        elif node_type == "Bitmap Heap Scan":
            counts["bitmap_scan_count"] += 1
        elif node_type == "Nested Loop":
            counts["nested_loop_count"] += 1
            counts["join_count"] += 1
        elif node_type == "Hash Join":
            counts["hash_join_count"] += 1
            counts["join_count"] += 1
        elif node_type == "Merge Join":
            counts["merge_join_count"] += 1
            counts["join_count"] += 1
        elif node_type == "Sort":
            counts["sort_count"] += 1
        elif node_type == "Aggregate":
            counts["aggregate_count"] += 1
        elif node_type == "Limit":
            counts["limit_count"] += 1
        elif node_type in ("Gather", "Gather Merge"):
            counts["gather_count"] += 1

        if node.get("Parent Relationship") in ("SubPlan", "InitPlan"):
            counts["subplan_count"] += 1

        if node_type in SCAN_NODE_TYPES:
            scan_rows.append(int(node.get("Plan Rows", 0)))

    features: dict[str, float | int] = {
        "total_cost": float(root.get("Total Cost", 0.0)),
        "startup_cost": float(root.get("Startup Cost", 0.0)),
        "plan_rows": int(root.get("Plan Rows", 0)),
        "plan_width": int(root.get("Plan Width", 0)),
        "seq_scan_count": counts["seq_scan_count"],
        "index_scan_count": counts["index_scan_count"],
        "bitmap_scan_count": counts["bitmap_scan_count"],
        "join_count": counts["join_count"],
        "nested_loop_count": counts["nested_loop_count"],
        "hash_join_count": counts["hash_join_count"],
        "merge_join_count": counts["merge_join_count"],
        "sort_count": counts["sort_count"],
        "aggregate_count": counts["aggregate_count"],
        "node_count": counts["node_count"],
        "plan_depth": counts["plan_depth"],
        "scan_rows_sum": sum(scan_rows),
        "max_scan_rows": max(scan_rows) if scan_rows else 0,
        "limit_count": counts["limit_count"],
        "gather_count": counts["gather_count"],
        "subplan_count": counts["subplan_count"],
    }
    return {name: features[name] for name in FEATURE_NAMES}


def iter_node_actuals(
    plan: dict[str, Any],
) -> Iterator[tuple[dict[str, Any], float, float | None]]:
    for node, _depth, _parent in walk_nodes(plan):
        est_rows = float(node.get("Plan Rows", 0))
        act_rows = node.get("Actual Rows")
        act_loops = node.get("Actual Loops", 1)
        act_total = (
            float(act_rows) * float(act_loops) if act_rows is not None else None
        )
        yield node, est_rows, act_total


def extract_actuals(plan: dict[str, Any]) -> dict[str, float | int | None]:
    root = plan.get("Plan", {})
    act_rows = root.get("Actual Rows")
    act_loops = root.get("Actual Loops", 1)
    root_actual_rows = (
        int(act_rows) * int(act_loops) if act_rows is not None else None
    )
    return {
        "execution_time_ms": plan.get("Execution Time"),
        "planning_time_ms": plan.get("Planning Time"),
        "actual_rows": root_actual_rows,
        "shared_hit_blocks": root.get("Shared Hit Blocks"),
        "shared_read_blocks": root.get("Shared Read Blocks"),
    }
