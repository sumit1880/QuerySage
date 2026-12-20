import json
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / "backend" / ".env"

if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

sys.path.insert(0, str(ROOT / "backend"))

from app.analyzer import analyze_with_prediction  # noqa: E402
from app.benchmark import run_benchmark  # noqa: E402
from app.validator import validate_sql  # noqa: E402

BENCHMARK_CSV = ROOT / "ml" / "benchmark_data.csv"
OUT_JSON = ROOT / "ml" / "holdout_results.json"

HOLDOUT_QUERIES: list[tuple[str, str]] = [
    (
        "three_table_join_group_by",
        (
            "SELECT o.status, COUNT(*) AS item_rows, SUM(oi.quantity * oi.unit_price) AS revenue "
            "FROM customers c "
            "JOIN orders o ON o.customer_id = c.customer_id "
            "JOIN order_items oi ON oi.order_id = o.order_id "
            "WHERE c.city = 'Pune' "
            "GROUP BY o.status"
        ),
    ),
    (
        "left_join_having",
        (
            "SELECT c.city, COUNT(o.order_id) AS order_cnt "
            "FROM customers c "
            "LEFT JOIN orders o ON o.customer_id = c.customer_id "
            "GROUP BY c.city "
            "HAVING COUNT(o.order_id) > 20000"
        ),
    ),
    (
        "exists_subquery",
        (
            "SELECT c.customer_id, c.name "
            "FROM customers c "
            "WHERE c.city = 'Jaipur' "
            "AND EXISTS ("
            "SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id AND o.status = 'Returned'"
            ")"
        ),
    ),
    (
        "distinct_order_by",
        (
            "SELECT DISTINCT c.city, o.status "
            "FROM customers c "
            "JOIN orders o ON o.customer_id = c.customer_id "
            "WHERE o.total_amount > 2000 "
            "ORDER BY c.city, o.status"
        ),
    ),
    (
        "date_trunc_month_city",
        (
            "SELECT DATE_TRUNC('month', o.order_date) AS month_bucket, COUNT(*) AS orders_cnt "
            "FROM orders o "
            "JOIN customers c ON c.customer_id = o.customer_id "
            "WHERE c.city = 'Mumbai' "
            "GROUP BY DATE_TRUNC('month', o.order_date) "
            "ORDER BY month_bucket"
        ),
    ),
    (
        "in_list_products",
        (
            "SELECT product_id, name, category, price, stock "
            "FROM products "
            "WHERE category IN ('Electronics', 'Books', 'Toys') AND stock < 50"
        ),
    ),
    (
        "offset_limit_orders",
        (
            "SELECT order_id, customer_id, status, total_amount "
            "FROM orders "
            "WHERE status = 'Shipped' "
            "ORDER BY total_amount DESC "
            "OFFSET 500 LIMIT 25"
        ),
    ),
    (
        "join_between_price",
        (
            "SELECT oi.item_id, p.name, oi.quantity, p.price "
            "FROM order_items oi "
            "JOIN products p ON p.product_id = oi.product_id "
            "WHERE p.price BETWEEN 300 AND 750 AND oi.quantity >= 4 "
            "LIMIT 500"
        ),
    ),
    (
        "nested_from_agg",
        (
            "SELECT sub.status, AVG(sub.order_total) AS avg_total "
            "FROM ("
            "SELECT order_id, status, SUM(total_amount) AS order_total "
            "FROM orders WHERE order_date >= '2024-06-01' GROUP BY order_id, status"
            ") sub "
            "GROUP BY sub.status"
        ),
    ),
    (
        "union_all_counts",
        (
            "SELECT 'high_value_orders' AS bucket, COUNT(*) AS cnt "
            "FROM orders WHERE total_amount > 5000 "
            "UNION ALL "
            "SELECT 'low_stock_products' AS bucket, COUNT(*) AS cnt "
            "FROM products WHERE stock < 20"
        ),
    ),
]


def _fit_cost_baseline() -> LinearRegression:
    df = pd.read_csv(BENCHMARK_CSV)
    X_cost = np.log1p(df["total_cost"].to_numpy(dtype=float)).reshape(-1, 1)
    y_log = np.log1p(df["execution_time_ms"].to_numpy(dtype=float))
    model = LinearRegression()
    model.fit(X_cost, y_log)
    return model


def _summary_stats(records: list[dict], pred_key: str) -> dict[str, float]:
    actuals = np.array([r["actual_ms"] for r in records], dtype=float)
    preds = np.array([r[pred_key] for r in records], dtype=float)
    denom = np.maximum(actuals, 1e-6)
    ape_pct = np.abs(actuals - preds) / denom * 100.0
    ratios = preds / denom
    within_2x = float(np.mean((ratios >= 0.5) & (ratios <= 2.0)))
    return {
        "medape_pct": round(float(statistics.median(ape_pct.tolist())), 2),
        "within_2x": round(within_2x, 4),
    }


def main() -> None:
    baseline = _fit_cost_baseline()
    validated = [(label, validate_sql(sql)) for label, sql in HOLDOUT_QUERIES]

    records: list[dict] = []
    for label, sql in validated:
        analysis = analyze_with_prediction(sql)
        bench = run_benchmark(sql)

        cost = float(analysis["estimated_total_cost"])
        pred_rf = float(analysis["predicted_time_ms"])
        actual_ms = float(bench["actual_time_ms"])
        denom = max(actual_ms, 1e-6)

        base_log = float(baseline.predict(np.array([[np.log1p(cost)]]))[0])
        pred_base = round(max(float(np.expm1(base_log)), 0.0), 2)

        records.append(
            {
                "label": label,
                "sql": sql,
                "root_node": analysis["plan"]["Plan"]["Node Type"],
                "estimated_total_cost": cost,
                "rf_predicted_ms": pred_rf,
                "actual_ms": actual_ms,
                "rf_ratio": round(pred_rf / denom, 3),
                "baseline_predicted_ms": pred_base,
                "baseline_ratio": round(pred_base / denom, 3),
                "run_times_ms": bench["run_times_ms"],
            }
        )

    rf_summary = _summary_stats(records, "rf_predicted_ms")
    base_summary = _summary_stats(records, "baseline_predicted_ms")

    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "count": len(records),
        "rf_summary": rf_summary,
        "baseline_summary": base_summary,
        "queries": records,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    headers = (
        "Label",
        "RF ms",
        "Actual ms",
        "RF Ratio",
        "Base ms",
        "Base Ratio",
        "Root Node",
    )
    rows = [
        (
            r["label"],
            f"{r['rf_predicted_ms']:.2f}",
            f"{r['actual_ms']:.2f}",
            f"{r['rf_ratio']:.3f}",
            f"{r['baseline_predicted_ms']:.2f}",
            f"{r['baseline_ratio']:.3f}",
            r["root_node"],
        )
        for r in records
    ]
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in rows))
        for i in range(len(headers))
    ]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*("-" * w for w in widths)))
    for row in rows:
        print(fmt.format(*row))

    print("\n=== HOLDOUT SUMMARY ===")
    print(
        f"Random Forest       : MedAPE={rf_summary['medape_pct']:.2f}% | "
        f"within_2x={rf_summary['within_2x']:.4f}"
    )
    print(
        f"Linear Cost Baseline: MedAPE={base_summary['medape_pct']:.2f}% | "
        f"within_2x={base_summary['within_2x']:.4f}"
    )


if __name__ == "__main__":
    main()
