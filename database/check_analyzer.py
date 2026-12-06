import json
import os
import sys
from collections import Counter
from pathlib import Path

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
from app.query_catalog import CATALOG, render  # noqa: E402
from app.recommendations import SEQ_SCAN_SELECTIVITY_THRESHOLD  # noqa: E402

HAND_PICKED = [
    (
        "1. Selective orders filter (customer_id = 150)",
        "SELECT * FROM orders WHERE customer_id = 150",
    ),
    (
        "2. Non-selective orders filter (status = 'Delivered')",
        "SELECT * FROM orders WHERE status = 'Delivered'",
    ),
    (
        "3. Primary-key orders lookup (order_id = 1000)",
        "SELECT * FROM orders WHERE order_id = 1000",
    ),
    (
        "4. Two-table join of orders and customers with selective filter",
        (
            "SELECT o.order_id, c.name, o.total_amount "
            "FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
            "WHERE o.customer_id = 150"
        ),
    ),
    (
        "5. ORDER BY on large table with LIMIT",
        (
            "SELECT order_id, customer_id, order_date, total_amount "
            "FROM orders ORDER BY order_date DESC LIMIT 20"
        ),
    ),
]


def main() -> None:
    rows = []
    exceptions: list[str] = []
    threshold_violations: list[str] = []

    for template in CATALOG:
        tid = template["id"]
        n_variants = len(template["variants"])
        costs: list[float] = []
        plan_rows_list: list[int] = []
        node_counts: list[int] = []
        depths: list[int] = []
        rule_counts: Counter[str] = Counter()

        for idx in range(n_variants):
            sql = render(tid, idx)
            try:
                res = analyze_query(sql)
                feat = res["features"]
                costs.append(float(feat["total_cost"]))
                plan_rows_list.append(int(feat["plan_rows"]))
                node_counts.append(int(feat["node_count"]))
                depths.append(int(feat["plan_depth"]))
                for rec in res["recommendations"]:
                    rid = rec["rule_id"]
                    rule_counts[rid] += 1
                    if rid == "sequential_scan":
                        ev = rec["evidence"]
                        ratio = ev["estimated_rows"] / ev["table_rows"]
                        if ratio >= SEQ_SCAN_SELECTIVITY_THRESHOLD:
                            threshold_violations.append(
                                f"{tid}[v{idx}]: ratio {ratio:.4f} >= {SEQ_SCAN_SELECTIVITY_THRESHOLD}"
                            )
            except Exception as exc:
                exceptions.append(f"{tid}[v{idx}]: {exc}")

        rule_summary = (
            ", ".join(f"{k}:{v}" for k, v in sorted(rule_counts.items()))
            if rule_counts
            else "none"
        )
        rows.append(
            (
                tid,
                str(n_variants),
                f"{min(costs):.1f} .. {max(costs):.1f}" if costs else "n/a",
                f"{min(plan_rows_list)} .. {max(plan_rows_list)}" if plan_rows_list else "n/a",
                f"{min(node_counts)} .. {max(node_counts)}" if node_counts else "n/a",
                f"{min(depths)} .. {max(depths)}" if depths else "n/a",
                rule_summary,
            )
        )

    headers = (
        "ID",
        "N",
        "total_cost (min..max)",
        "plan_rows (min..max)",
        "nodes",
        "depth",
        "rule_id counts",
    )
    widths = [
        max(len(headers[i]), *(len(r[i]) for r in rows))
        for i in range(len(headers))
    ]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*("-" * w for w in widths)))
    for row in rows:
        print(fmt.format(*row))

    print(f"\nExceptions: {len(exceptions)}")
    for item in exceptions:
        print(f"  - {item}")

    print(f"Seq-scan threshold violations: {len(threshold_violations)}")
    for item in threshold_violations:
        print(f"  - {item}")

    print("\n=== HAND-PICKED QUERIES ===")
    for label, sql in HAND_PICKED:
        res = analyze_query(sql)
        print(f"\n--- {label} ---")
        print(f"SQL: {sql}")
        print(json.dumps(res["recommendations"], indent=2))

    if exceptions or threshold_violations:
        sys.exit(1)


if __name__ == "__main__":
    main()
