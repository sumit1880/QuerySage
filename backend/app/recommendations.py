import re
from typing import Any

from app.plan_features import iter_node_actuals, walk_nodes
from app.schemas import Recommendation

# Minimum estimated table rows before flagging a filtered sequential scan.
MIN_TABLE_ROWS_FOR_SEQ_SCAN = 10_000
# Maximum ratio of filtered rows to table rows for a seq scan to be considered selective.
SEQ_SCAN_SELECTIVITY_THRESHOLD = 0.15
# Minimum estimated rows on a Sort node to flag as expensive.
EXPENSIVE_SORT_ROWS = 50_000
# Minimum estimated outer rows on a Nested Loop join to flag as potentially slow.
NESTED_LOOP_LARGE_OUTER_ROWS = 1_000
# Root estimated rows above which a query is flagged for returning a large result set.
LARGE_RESULT_ROWS = 100_000
# Minimum factor between estimated and actual rows to flag a cardinality mismatch.
ROW_MISMATCH_FACTOR = 10.0
# Minimum actual rows required before reporting a cardinality mismatch.
ROW_MISMATCH_MIN_ACTUAL = 1_000

SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}


def _build_parent_map(
    plan: dict[str, Any],
) -> dict[int, dict[str, Any] | None]:
    parents: dict[int, dict[str, Any] | None] = {}
    for node, _depth, parent in walk_nodes(plan):
        parents[id(node)] = parent
    return parents


def _find_gather_ancestor(
    node: dict[str, Any],
    parents: dict[int, dict[str, Any] | None],
) -> dict[str, Any] | None:
    cur = parents.get(id(node))
    while cur is not None:
        if cur.get("Node Type") in ("Gather", "Gather Merge"):
            return cur
        cur = parents.get(id(cur))
    return None


def _effective_scan_rows(
    node: dict[str, Any],
    parents: dict[int, dict[str, Any] | None],
) -> int:
    plan_rows = int(node.get("Plan Rows", 0))
    if not node.get("Parallel Aware"):
        return plan_rows
    parent = parents.get(id(node))
    if parent is not None and parent.get("Node Type") == "Gather":
        return int(parent.get("Plan Rows", plan_rows))
    gather = _find_gather_ancestor(node, parents)
    if gather is not None:
        workers = int(gather.get("Workers Planned", 0))
        if workers > 0:
            return int(round(plan_rows * (1.0 + 0.7 * workers)))
    return plan_rows


def _seq_scan_severity(table_rows: int, selectivity: float) -> str:
    if (table_rows >= 100_000 and selectivity < 0.05) or (
        table_rows >= 250_000 and selectivity < 0.10
    ):
        return "high"
    if table_rows >= 50_000 or selectivity < 0.05:
        return "medium"
    return "low"


def detect_sequential_scans(
    plan: dict[str, Any],
    table_stats: dict[str, int],
) -> list[Recommendation]:
    # Unfiltered seq scans, small-table seq scans, and seq scans returning a large
    # share of the table are skipped because sequential I/O is often optimal there.
    findings: list[Recommendation] = []
    parents = _build_parent_map(plan)

    for node, _depth, _parent in walk_nodes(plan):
        if node.get("Node Type") != "Seq Scan":
            continue
        filter_text = node.get("Filter")
        relation = node.get("Relation Name")
        if not filter_text or not relation:
            continue

        table_rows = int(table_stats.get(relation, 0))
        if table_rows < MIN_TABLE_ROWS_FOR_SEQ_SCAN:
            continue

        est_rows = _effective_scan_rows(node, parents)
        selectivity = est_rows / table_rows
        if selectivity >= SEQ_SCAN_SELECTIVITY_THRESHOLD:
            continue

        severity = _seq_scan_severity(table_rows, selectivity)
        pct = round(selectivity * 100, 2)
        findings.append(
            Recommendation(
                rule_id="sequential_scan",
                severity=severity,
                issue=(
                    f"Sequential scan on {relation} filters to ~{est_rows:,} "
                    f"of {table_rows:,} rows ({pct}%)."
                ),
                evidence={
                    "node_type": "Seq Scan",
                    "relation": relation,
                    "filter": filter_text,
                    "estimated_rows": est_rows,
                    "table_rows": table_rows,
                    "selectivity": round(selectivity, 4),
                    "total_cost": node.get("Total Cost"),
                },
                suggestion=(
                    f"Review whether an index on {relation} can satisfy the filter "
                    "instead of scanning the full table."
                ),
                benefit_and_limits=(
                    "Can substantially reduce I/O on selective queries, though indexes "
                    "add storage overhead and slow down writes."
                ),
            )
        )
    return findings


def _limit_above_sort(
    sort_node: dict[str, Any],
    parents: dict[int, dict[str, Any] | None],
) -> bool:
    cur = parents.get(id(sort_node))
    if cur is None:
        return False
    if cur.get("Node Type") == "Limit":
        return True
    if cur.get("Node Type") in ("Gather", "Gather Merge"):
        above = parents.get(id(cur))
        return above is not None and above.get("Node Type") == "Limit"
    return False


def detect_expensive_sorts(plan: dict[str, Any]) -> list[Recommendation]:
    findings: list[Recommendation] = []
    parents = _build_parent_map(plan)

    for node, _depth, _parent in walk_nodes(plan):
        if node.get("Node Type") != "Sort":
            continue
        est_rows = int(node.get("Plan Rows", 0))
        sort_method = str(node.get("Sort Method", ""))
        spilled = "external" in sort_method.lower()

        if est_rows < EXPENSIVE_SORT_ROWS and not spilled:
            continue

        is_top_n = _limit_above_sort(node, parents)
        children = node.get("Plans", [])
        child_is_seq_scan = bool(
            children and children[0].get("Node Type") == "Seq Scan"
        )
        sort_keys = node.get("Sort Key", [])

        if is_top_n and child_is_seq_scan:
            issue = (
                f"Top-N sort over ~{est_rows:,} estimated rows sourced from a "
                "sequential scan."
            )
            suggestion = (
                "Consider indexing the ORDER BY columns (or filter + sort columns) "
                "so PostgreSQL can stop early via an index scan instead of sorting."
            )
        elif is_top_n:
            issue = f"Top-N sort processing ~{est_rows:,} estimated rows."
            suggestion = (
                "Narrow the input rows with selective filters before sorting for the LIMIT."
            )
        else:
            issue = f"Full sort over ~{est_rows:,} estimated rows."
            suggestion = (
                "Reduce rows entering the sort via stronger filters or pre-aggregation."
            )

        if spilled:
            issue += f" Sort spilled to disk ({sort_method})."
            suggestion += " Increasing work_mem for this session can keep the sort in memory."

        severity = "high" if spilled or est_rows >= 200_000 else "medium"
        evidence: dict[str, Any] = {
            "node_type": "Sort",
            "estimated_rows": est_rows,
            "sort_key": sort_keys,
            "top_n": is_top_n,
            "total_cost": node.get("Total Cost"),
        }
        if sort_method:
            evidence["sort_method"] = sort_method

        findings.append(
            Recommendation(
                rule_id="expensive_sort",
                severity=severity,
                issue=issue,
                evidence=evidence,
                suggestion=suggestion,
                benefit_and_limits=(
                    "Avoids CPU and memory pressure from sorting large sets; higher "
                    "work_mem increases per-sort memory usage under concurrency."
                ),
            )
        )
    return findings


def _contains_seq_scan(node: dict[str, Any]) -> dict[str, Any] | None:
    if node.get("Node Type") == "Seq Scan":
        return node
    for child in node.get("Plans", ()):
        found = _contains_seq_scan(child)
        if found is not None:
            return found
    return None


def detect_join_issues(plan: dict[str, Any]) -> list[Recommendation]:
    findings: list[Recommendation] = []

    for node, _depth, _parent in walk_nodes(plan):
        if node.get("Node Type") != "Nested Loop":
            continue
        children = node.get("Plans", [])
        if len(children) < 2:
            continue

        outer = children[0]
        inner = children[1]
        outer_rows = int(outer.get("Plan Rows", 0))
        inner_seq_scan = _contains_seq_scan(inner)
        join_filter = node.get("Join Filter")

        if outer_rows < NESTED_LOOP_LARGE_OUTER_ROWS and inner_seq_scan is None:
            continue

        if inner_seq_scan is not None:
            inner_rel = inner_seq_scan.get("Relation Name", "inner table")
            severity = "high" if outer_rows >= 100 else "medium"
            issue = (
                f"Nested Loop scans {inner_rel} sequentially on the inner side "
                f"(outer estimated rows: {outer_rows:,})."
            )
            suggestion = (
                f"Index the join key on {inner_rel} or reduce the outer row count "
                "so the planner avoids repeated sequential scans."
            )
        else:
            severity = "high" if outer_rows >= 10_000 else "medium"
            issue = (
                f"Nested Loop join has a large outer input (~{outer_rows:,} rows)."
            )
            suggestion = (
                "Filter the outer input earlier or verify table statistics so the "
                "planner can choose a Hash Join when joining many rows."
            )

        evidence: dict[str, Any] = {
            "node_type": "Nested Loop",
            "outer_estimated_rows": outer_rows,
            "inner_node_type": inner.get("Node Type"),
            "total_cost": node.get("Total Cost"),
        }
        if inner_seq_scan is not None:
            evidence["inner_relation"] = inner_seq_scan.get("Relation Name")
        if join_filter:
            evidence["join_filter"] = join_filter

        findings.append(
            Recommendation(
                rule_id="nested_loop_issue",
                severity=severity,
                issue=issue,
                evidence=evidence,
                suggestion=suggestion,
                benefit_and_limits=(
                    "Replacing repeated inner scans with an index lookup or hash join "
                    "scales much better as outer rows grow; extra indexes add write cost."
                ),
            )
        )
    return findings


def detect_large_results(plan: dict[str, Any]) -> list[Recommendation]:
    root = plan.get("Plan", {})
    est_rows = int(root.get("Plan Rows", 0))
    if est_rows <= LARGE_RESULT_ROWS:
        return []

    severity = "high" if est_rows >= 500_000 else "medium"
    return [
        Recommendation(
            rule_id="large_result_set",
            severity=severity,
            issue=f"Query is estimated to return {est_rows:,} rows.",
            evidence={
                "node_type": root.get("Node Type"),
                "estimated_rows": est_rows,
                "plan_width": root.get("Plan Width"),
                "total_cost": root.get("Total Cost"),
            },
            suggestion=(
                "Add or tighten WHERE filters, select only required columns, and "
                "apply LIMIT/pagination if only top results are needed."
            ),
            benefit_and_limits=(
                "Reduces network transfer, serialization, and memory usage; only "
                "applicable when the caller does not require the full dataset."
            ),
        )
    ]


def detect_row_mismatch(plan_with_actuals: dict[str, Any]) -> list[Recommendation]:
    findings: list[Recommendation] = []
    for node, est_rows, actual_total in iter_node_actuals(plan_with_actuals):
        if actual_total is None or actual_total < ROW_MISMATCH_MIN_ACTUAL:
            continue
        est_safe = max(est_rows, 1.0)
        act_safe = max(actual_total, 1.0)
        factor = max(est_safe / act_safe, act_safe / est_safe)
        if factor < ROW_MISMATCH_FACTOR:
            continue

        severity = "high" if factor >= 50.0 else "medium"
        evidence: dict[str, Any] = {
            "node_type": node.get("Node Type"),
            "estimated_rows": int(round(est_rows)),
            "actual_rows": int(round(actual_total)),
            "mismatch_factor": round(factor, 1),
        }
        if node.get("Relation Name"):
            evidence["relation"] = node.get("Relation Name")

        findings.append(
            Recommendation(
                rule_id="row_estimate_mismatch",
                severity=severity,
                issue=(
                    f"{node.get('Node Type')} estimated {int(round(est_rows)):,} rows "
                    f"but actually produced {int(round(actual_total)):,} rows "
                    f"({factor:.1f}x difference)."
                ),
                evidence=evidence,
                suggestion=(
                    "Run ANALYZE on the involved tables or consider extended statistics "
                    "for correlated columns so the planner estimates selectivity accurately."
                ),
                benefit_and_limits=(
                    "Accurate row estimates help PostgreSQL pick better join orders and "
                    "scan strategies; stale stats return if tables undergo heavy writes."
                ),
            )
        )
    return findings
