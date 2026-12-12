import os
import statistics
import sys
from collections import Counter
from pathlib import Path

import psycopg
from psycopg import sql as pg_sql

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / "backend" / ".env"

if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

sys.path.insert(0, str(ROOT / "backend"))

from app.analyzer import analyze_query  # noqa: E402
from app.plan_features import walk_nodes  # noqa: E402
from app.query_catalog import CATALOG, render  # noqa: E402
from app.validator import validate_sql  # noqa: E402

TIMEOUT_MS = 30_000


def _explain_json(cur: psycopg.Cursor, query_sql: str, analyze: bool) -> dict:
    prefix = "EXPLAIN (ANALYZE, FORMAT JSON) " if analyze else "EXPLAIN (FORMAT JSON) "
    row = cur.execute(prefix + query_sql).fetchone()
    return row[0][0]


def _median_analyze_ms(cur: psycopg.Cursor, query_sql: str) -> float:
    _explain_json(cur, query_sql, analyze=True)
    times = []
    for _ in range(3):
        plan = _explain_json(cur, query_sql, analyze=True)
        times.append(float(plan["Execution Time"]))
    return round(statistics.median(times), 2)


def _uses_any_index(plan: dict, index_names: set[str]) -> bool:
    for node, _depth, _parent in walk_nodes(plan):
        if node.get("Index Name") in index_names:
            return True
    return False


def main() -> None:
    admin_url = os.environ.get("ADMIN_DATABASE_URL", "")
    if not admin_url:
        raise RuntimeError("ADMIN_DATABASE_URL is not set")

    results: list[dict] = []
    verdict_counts: Counter[str] = Counter()
    flagged_cases: list[dict] = []

    with psycopg.connect(
        admin_url,
        autocommit=False,
        options=f"-c statement_timeout={TIMEOUT_MS}",
    ) as conn:
        for template in CATALOG:
            tid = template["id"]
            n_vars = len(template["variants"])
            sample_indices = sorted({0, n_vars // 2, n_vars - 1})

            for vi in sample_indices:
                raw_sql = render(tid, vi)
                cleaned_sql = validate_sql(raw_sql)

                with conn.cursor() as cur:
                    pre_plan = _explain_json(cur, cleaned_sql, analyze=False)
                    pre_root = pre_plan["Plan"]["Node Type"]
                    pre_cost = float(pre_plan["Plan"]["Total Cost"])
                    pre_ms = _median_analyze_ms(cur, cleaned_sql)
                conn.rollback()

                analysis = analyze_query(cleaned_sql)
                idx_recs = [
                    r for r in analysis["recommendations"]
                    if r["rule_id"] == "index_suggestion"
                ]

                if not idx_recs:
                    verdict = "no suggestion"
                    verdict_counts[verdict] += 1
                    results.append(
                        {
                            "tid": tid,
                            "vi": vi,
                            "index": "-",
                            "root_before": pre_root,
                            "root_after": "-",
                            "used": "-",
                            "cost_before": f"{pre_cost:.1f}",
                            "cost_after": "-",
                            "ms_before": f"{pre_ms:.2f}",
                            "ms_after": "-",
                            "verdict": verdict,
                        }
                    )
                    continue

                created_names: set[str] = set()
                affected_tables: list[str] = []
                idx_labels: list[str] = []

                try:
                    with conn.cursor() as cur:
                        for k, rec in enumerate(idx_recs):
                            ev = rec["evidence"]
                            table = ev["relation"]
                            cols = ev["columns"]
                            idx_name = f"idx_qs_verify_{tid}_{vi}_{k}"
                            created_names.add(idx_name)
                            if table not in affected_tables:
                                affected_tables.append(table)
                            idx_labels.append(f"{table}({','.join(cols)})")

                            ddl = pg_sql.SQL("CREATE INDEX {} ON {} ({})").format(
                                pg_sql.Identifier(idx_name),
                                pg_sql.Identifier(table),
                                pg_sql.SQL(", ").join(
                                    pg_sql.Identifier(c) for c in cols
                                ),
                            )
                            cur.execute(ddl)

                        for table in affected_tables:
                            cur.execute(
                                pg_sql.SQL("ANALYZE {}").format(pg_sql.Identifier(table))
                            )

                        post_plan = _explain_json(cur, cleaned_sql, analyze=False)
                        post_root = post_plan["Plan"]["Node Type"]
                        post_cost = float(post_plan["Plan"]["Total Cost"])
                        used = _uses_any_index(post_plan, created_names)
                        post_ms = _median_analyze_ms(cur, cleaned_sql)
                finally:
                    conn.rollback()

                if post_ms >= pre_ms * 1.20:
                    verdict = "worse"
                elif used and post_ms <= pre_ms * 0.80:
                    verdict = "helped"
                else:
                    verdict = "no effect"

                verdict_counts[verdict] += 1
                row_info = {
                    "tid": tid,
                    "vi": vi,
                    "index": "; ".join(idx_labels),
                    "root_before": pre_root,
                    "root_after": post_root,
                    "used": "yes" if used else "no",
                    "cost_before": f"{pre_cost:.1f}",
                    "cost_after": f"{post_cost:.1f}",
                    "ms_before": f"{pre_ms:.2f}",
                    "ms_after": f"{post_ms:.2f}",
                    "verdict": verdict,
                }
                results.append(row_info)
                if verdict in ("no effect", "worse"):
                    flagged_cases.append(row_info)

        with conn.cursor() as cur:
            remaining_indexes = cur.execute(
                """
                SELECT tablename, indexname
                FROM pg_indexes
                WHERE schemaname = 'public'
                ORDER BY tablename, indexname
                """
            ).fetchall()

    headers = (
        "ID",
        "Var",
        "Suggested Index",
        "Root Before -> After",
        "Used",
        "Cost Before -> After",
        "Median ms Before -> After",
        "Verdict",
    )
    table_rows = [
        (
            r["tid"],
            f"v{r['vi']}",
            r["index"],
            f"{r['root_before']} -> {r['root_after']}",
            r["used"],
            f"{r['cost_before']} -> {r['cost_after']}",
            f"{r['ms_before']} -> {r['ms_after']}",
            r["verdict"],
        )
        for r in results
    ]
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in table_rows))
        for i in range(len(headers))
    ]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*("-" * w for w in widths)))
    for row in table_rows:
        print(fmt.format(*row))

    print("\n=== SUMMARY ===")
    for label in ("helped", "no effect", "worse", "no suggestion"):
        print(f"  {label}: {verdict_counts[label]}")

    if flagged_cases:
        print("\n=== NO EFFECT / WORSE CASES ===")
        for c in flagged_cases:
            print(
                f"  - {c['tid']} v{c['vi']} [{c['index']}]: "
                f"{c['ms_before']}ms -> {c['ms_after']}ms, used={c['used']} ({c['verdict']})"
            )

    print("\n=== REMAINING PG_INDEXES (public) ===")
    for tbl, idx in remaining_indexes:
        print(f"  {tbl}: {idx}")


if __name__ == "__main__":
    main()
