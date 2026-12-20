import csv
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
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

from app.explain import ExplainError, run_explain, run_explain_analyze  # noqa: E402
from app.plan_features import FEATURE_NAMES, extract_features  # noqa: E402
from app.query_catalog import CATALOG, render  # noqa: E402
from app.validator import SqlValidationError, validate_sql  # noqa: E402

TABLES = ("customers", "products", "orders", "order_items")

FK_INDEXES = [
    ("bench_orders_customer_id", "orders", "customer_id"),
    ("bench_order_items_order_id", "order_items", "order_id"),
    ("bench_order_items_product_id", "order_items", "product_id"),
]

FILTER_INDEXES = [
    ("bench_orders_status", "orders", "status"),
    ("bench_orders_order_date", "orders", "order_date"),
    ("bench_customers_city", "customers", "city"),
    ("bench_products_category", "products", "category"),
    ("bench_products_price", "products", "price"),
]

INDEX_STATES: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("pk_only", []),
    ("fk", FK_INDEXES),
    ("fk_plus_filters", FK_INDEXES + FILTER_INDEXES),
]

OUT_CSV = ROOT / "ml" / "benchmark_data.csv"


def _drop_bench_indexes(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        """
        SELECT indexname
        FROM pg_indexes
        WHERE schemaname = 'public' AND indexname LIKE 'bench_%'
        ORDER BY indexname
        """
    ).fetchall()
    for (idx_name,) in rows:
        conn.execute(
            pg_sql.SQL("DROP INDEX IF EXISTS {}").format(pg_sql.Identifier(idx_name))
        )


def _analyze_tables(conn: psycopg.Connection) -> None:
    for table in TABLES:
        conn.execute(pg_sql.SQL("ANALYZE {}").format(pg_sql.Identifier(table)))


def _apply_index_state(
    conn: psycopg.Connection,
    indexes: list[tuple[str, str, str]],
) -> None:
    _drop_bench_indexes(conn)
    for idx_name, table, col in indexes:
        conn.execute(
            pg_sql.SQL("CREATE INDEX {} ON {} ({})").format(
                pg_sql.Identifier(idx_name),
                pg_sql.Identifier(table),
                pg_sql.Identifier(col),
            )
        )
    _analyze_tables(conn)


def _print_summary(rows: list[dict], skipped: list[tuple[str, str, int, str]]) -> None:
    df = pd.DataFrame(rows)
    print("\n=== DATASET SUMMARY ===", flush=True)
    print(f"Total rows: {len(df)}", flush=True)
    print("\nRows per state:", flush=True)
    for state, cnt in df["state"].value_counts().items():
        print(f"  {state}: {cnt}", flush=True)

    print("\nRows per template:", flush=True)
    for tid, cnt in df["template_id"].value_counts().sort_index().items():
        print(f"  {tid}: {cnt}", flush=True)

    print(f"\nSkipped queries: {len(skipped)}", flush=True)
    for state, tid, vi, reason in skipped:
        print(f"  - {state} {tid} v{vi}: {reason}", flush=True)

    times = df["execution_time_ms"].astype(float)
    print(
        "\nexecution_time_ms: "
        f"min={times.min():.3f}, "
        f"median={times.median():.3f}, "
        f"p95={np.percentile(times, 95):.3f}, "
        f"max={times.max():.3f}",
        flush=True,
    )

    spread = (df["time_max_ms"] - df["time_min_ms"]) / df["execution_time_ms"].replace(0, np.nan)
    print(f"Noise estimate (median relative spread): {spread.median():.4f}", flush=True)

    feat_df = df[FEATURE_NAMES]
    zero_var = [col for col in FEATURE_NAMES if feat_df[col].nunique(dropna=False) <= 1]
    print(f"Zero-variance features: {zero_var}", flush=True)

    num_cols = FEATURE_NAMES + ["execution_time_ms", "time_min_ms", "time_max_ms"]
    num_df = df[num_cols].astype(float)
    nan_count = int(num_df.isna().sum().sum())
    inf_count = int(np.isinf(num_df.to_numpy()).sum())
    print(f"NaN count: {nan_count}, Inf count: {inf_count}", flush=True)

    dup_rows = int(feat_df.duplicated().sum())
    print(f"Duplicated feature rows: {dup_rows}", flush=True)

    spearman = float(df["total_cost"].astype(float).corr(times, method="spearman"))
    print(f"Spearman correlation (total_cost vs execution_time_ms): {spearman:.4f}", flush=True)

    print("\nDistinct root_node_type per state:", flush=True)
    for state, grp in df.groupby("state"):
        counts = Counter(grp["root_node_type"])
        print(f"  {state}: {dict(sorted(counts.items()))}", flush=True)


def main() -> None:
    admin_url = os.environ.get("ADMIN_DATABASE_URL", "")
    if not admin_url:
        raise RuntimeError("ADMIN_DATABASE_URL is not set")

    all_rows: list[dict] = []
    skipped: list[tuple[str, str, int, str]] = []
    started = time.perf_counter()

    with psycopg.connect(admin_url, autocommit=True) as admin_conn:
        _drop_bench_indexes(admin_conn)
        _analyze_tables(admin_conn)

        try:
            for state_name, indexes in INDEX_STATES:
                print(
                    f"\n--- Applying index state: {state_name} ({len(indexes)} bench indexes) ---",
                    flush=True,
                )
                t0 = time.perf_counter()
                _apply_index_state(admin_conn, indexes)
                print(
                    f"State {state_name} ready in {time.perf_counter() - t0:.1f}s",
                    flush=True,
                )

                done_in_state = 0
                total_in_state = sum(len(t["variants"]) for t in CATALOG)

                for template in CATALOG:
                    tid = template["id"]
                    for vi in range(len(template["variants"])):
                        done_in_state += 1
                        raw_sql = render(tid, vi)
                        try:
                            cleaned_sql = validate_sql(raw_sql)
                            plain_plan = run_explain(cleaned_sql)
                            features = extract_features(plain_plan)
                            root_node_type = plain_plan["Plan"]["Node Type"]

                            # Warm-up run before three measured EXPLAIN ANALYZE runs.
                            run_explain_analyze(cleaned_sql)
                            measured: list[float] = []
                            for _ in range(3):
                                analyzed = run_explain_analyze(cleaned_sql)
                                exec_ms = analyzed.get("Execution Time")
                                if exec_ms is None:
                                    raise ExplainError("Missing Execution Time in ANALYZE output.")
                                measured.append(float(exec_ms))

                            row = {
                                "state": state_name,
                                "template_id": tid,
                                "variant_idx": vi,
                                "root_node_type": root_node_type,
                                **{name: features[name] for name in FEATURE_NAMES},
                                "execution_time_ms": round(statistics.median(measured), 3),
                                "time_min_ms": round(min(measured), 3),
                                "time_max_ms": round(max(measured), 3),
                            }
                            all_rows.append(row)
                        except (ExplainError, SqlValidationError, Exception) as exc:
                            reason = str(exc).splitlines()[0]
                            skipped.append((state_name, tid, vi, reason))
                            print(
                                f"  [SKIP] {state_name} {tid} v{vi}: {reason}",
                                flush=True,
                            )

                        if done_in_state % 20 == 0 or done_in_state == total_in_state:
                            elapsed = time.perf_counter() - started
                            print(
                                f"  [{state_name}] {done_in_state}/{total_in_state} queries "
                                f"(rows={len(all_rows)}, skipped={len(skipped)}, elapsed={elapsed:.1f}s)",
                                flush=True,
                            )
        finally:
            print("\nCleaning up bench_ indexes and re-analyzing...", flush=True)
            _drop_bench_indexes(admin_conn)
            _analyze_tables(admin_conn)

    fieldnames = [
        "state",
        "template_id",
        "variant_idx",
        "root_node_type",
        *FEATURE_NAMES,
        "execution_time_ms",
        "time_min_ms",
        "time_max_ms",
    ]
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Wrote {len(all_rows)} rows to {OUT_CSV}", flush=True)

    _print_summary(all_rows, skipped)


if __name__ == "__main__":
    main()
