# QuerySage

SQL performance advisor for PostgreSQL. Inspects query execution plans, extracts pre-execution structural features, estimates execution time with a Random Forest regressor, and surfaces rule-based index and query optimization suggestions.

## Overview and Problem Statement

PostgreSQL's `EXPLAIN` output reports planner cost in abstract units (`total_cost`), which is difficult to translate into expected runtime or concrete tuning actions. Developers often either guess at indexes or run expensive queries directly against production databases to measure timing. QuerySage pairs safe, pre-execution `EXPLAIN (FORMAT JSON)` inspection with deterministic plan-rule checks and a benchmark-calibrated Random Forest model, plus a guarded `EXPLAIN ANALYZE` mode for comparing predicted vs. actual runtime.

## Features

- **AST-Validated Read-Only SQL**: Rejects DDL/DML, multiple statements, `SELECT INTO`, row-locking clauses, system catalogs, and unsafe PostgreSQL functions before reaching the database.
- **Pre-Execution Plan Analysis**: Traverses PostgreSQL `EXPLAIN (FORMAT JSON)` trees to extract 20 structural features and render a collapsible execution plan tree.
- **Rule-Based Advisor**: Detects selective sequential scans, missing single or composite indexes (including correlated subplan outer references), expensive sorts, nested loop bottlenecks, large result sets, and runtime cardinality mismatches (`EXPLAIN ANALYZE`).
- **Execution Time Estimation**: Predicts execution time in milliseconds from pre-execution plan features and flags queries whose planner cost exceeds the training range (`697966.58`).
- **Guarded Benchmarking**: Executes 1 warm-up + 3 measured `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON)` runs with cost caps, timeouts, and single-flight locking.
- **Interactive Dashboard**: Single-page React interface for editing queries, selecting catalog examples, inspecting plan trees and recommendations, comparing predicted vs. actual benchmark timings, and reviewing model validation metrics.

## Tech Stack

- **Database**: PostgreSQL 16 (Docker), `psycopg` 3 (`psycopg[binary]`)
- **Backend**: Python 3.13, FastAPI, Pydantic Settings, `sqlglot`, Uvicorn
- **Machine Learning**: `scikit-learn`, `pandas`, `numpy`, `joblib`
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4 (`@tailwindcss/vite`), Recharts
- **Testing**: `pytest`, `httpx`

## Architecture

### Analysis Flow (`POST /analyze`)

```text
React UI --> POST /analyze --> sqlglot validator --> EXPLAIN (FORMAT JSON) [qs_readonly]
                                                              |
                                                              v
React UI <-- JSON Response <-- Random Forest + Rules <-- plan_features.py + pg_class/pg_index
```

### Benchmarking Flow (`POST /benchmark`)

```text
POST /benchmark --> acquire Lock (else 429) --> analyze_with_prediction()
                                                       |
                     cost > 2,000,000 --> 422          v (within cap)
                                          1 warm-up + 3 measured EXPLAIN ANALYZE (15s timeout)
                                                       |
                                                       v
                                          median ms + error stats + detect_row_mismatch()
```

## Database Schema and Index Strategy

Database `querysage` contains four deterministically seeded e-commerce tables (`database/schema.sql`, `database/seed.sql`):

- `customers` (`50,000` rows): `customer_id` PK, `name`, `email`, `city` (20 cities, skewed), `created_at`
- `products` (`10,000` rows): `product_id` PK, `name`, `category` (10 categories), `price`, `stock`
- `orders` (`500,000` rows): `order_id` PK, `customer_id` FK (skewed), `order_date` (3-year span), `status` (`Delivered` 60% / `Shipped` 15% / `Pending` 10% / `Cancelled` 8% / `Returned` 7%), `total_amount`
- `order_items` (`1,250,000` rows): `item_id` PK, `order_id` FK, `product_id` FK, `quantity`, `unit_price`

Only primary keys (`customers_pkey`, `products_pkey`, `orders_pkey`, `order_items_pkey`) are indexed in the baseline schema. Foreign-key and filter columns (`orders.customer_id`, `orders.status`, `orders.order_date`, `order_items.order_id`, `order_items.product_id`, `customers.city`, `products.category`) are intentionally unindexed so the planner produces sequential scans, hash joins, nested loops, bitmap scans, and sorts.

## Execution-Plan Analysis and Features

`backend/app/plan_features.py` walks the raw PostgreSQL plan tree once (`walk_nodes`) and extracts 20 pre-execution numeric features (`FEATURE_NAMES`), reading zero `Actual ...`, `Execution Time`, or block buffer fields:

- Cost and root shape: `total_cost`, `startup_cost`, `plan_rows`, `plan_width`
- Node counts: `seq_scan_count`, `index_scan_count`, `bitmap_scan_count`, `join_count`, `nested_loop_count`, `hash_join_count`, `merge_join_count`, `sort_count`, `aggregate_count`, `node_count`, `plan_depth`, `limit_count`, `gather_count`, `subplan_count`
- Leaf scan row estimates: `scan_rows_sum`, `max_scan_rows`

## ML Pipeline and Evaluation

- **Dataset (`ml/benchmark_data.csv`)**: `720` rows generated by running all `240` catalog queries (`20` templates x `12` variants) across three temporary index states (`pk_only`, `fk`, `fk_plus_filters`; `240` rows per state, `0` skipped). After generation, all temporary `bench_` indexes are dropped so only primary keys remain.
- **Target Measurement**: For each query and index state, `ml/generate_dataset.py` runs 1 warm-up execution followed by 3 measured `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON)` runs (`execution_time_ms` median=`32.501` ms, min=`0.037` ms, p95=`369.885` ms, max=`878.269` ms; median relative spread noise estimate=`0.1774`; Spearman correlation between `total_cost` and `execution_time_ms`=`0.9679`).
- **Model & Grouped Evaluation**: `RandomForestRegressor` (`n_estimators=200`, `min_samples_leaf=2`, `random_state=42`) trained on `log1p(execution_time_ms)` and evaluated with 5-fold `GroupKFold` grouped by `template_id` (`ml/train_model.py`, `ml/model_metrics.json`) so no template appears in both train and test folds.

| Model (5-fold GroupKFold) | MAE (ms) | RMSE (ms) | R2 (ms) | R2 (log) | MedAPE (%) | Within 2x |
|---|---|---|---|---|---|---|
| Random Forest | 42.195 | 93.699 | 0.3836 | 0.9244 | 42.02% | 0.7403 |
| Linear Cost Baseline | 42.552 | 91.405 | 0.4134 | 0.8028 | 58.73% | 0.5556 |
| Median Baseline | 72.446 | 128.892 | -0.1665 | -0.0886 | 87.72% | 0.2653 |

For reference only (not used for reporting), an ordinary shuffled 5-fold `KFold` yields `MAE=10.293` ms, `R2 (log)=0.9842`, `within_2x=0.9653` because variants of the same query template leak across train and test splits.

### Hold-Out Results (10 Non-Catalog Queries)

Catalog queries are in-sample template families, whereas `ml/holdout_eval.py` evaluates 10 hand-written queries (`ml/holdout_results.json`) with shapes absent from the catalog (`LEFT JOIN ... HAVING`, `EXISTS`, `DISTINCT`, `OFFSET ... LIMIT`, `UNION ALL`, nested `FROM` aggregation, etc.):

| Label | RF (ms) | Actual (ms) | RF Ratio | Baseline (ms) | Base Ratio | Root Node |
|---|---|---|---|---|---|---|
| three_table_join_group_by | 224.97 | 176.43 | 1.275 | 87.42 | 0.496 | Aggregate |
| left_join_having | 118.47 | 478.56 | 0.248 | 64.59 | 0.135 | Aggregate |
| exists_subquery | 39.42 | 58.30 | 0.676 | 57.67 | 0.989 | Hash Join |
| distinct_order_by | 58.72 | 171.01 | 0.343 | 54.96 | 0.321 | Unique |
| date_trunc_month_city | 185.63 | 107.55 | 1.726 | 74.09 | 0.689 | Aggregate |
| in_list_products | 0.55 | 1.18 | 0.466 | 2.38 | 2.019 | Seq Scan |
| offset_limit_orders | 35.42 | 48.97 | 0.723 | 50.79 | 1.037 | Limit |
| join_between_price | 0.96 | 5.41 | 0.178 | 1.17 | 0.216 | Limit |
| nested_from_agg | 91.17 | 182.06 | 0.501 | 80.50 | 0.442 | Aggregate |
| union_all_counts | 42.08 | 63.42 | 0.664 | 47.60 | 0.751 | Append |

Hold-out summary: Random Forest `MedAPE = 51.64%`, `within_2x = 0.6000` (`6/10` within 2x) vs. Linear Cost Baseline `MedAPE = 53.12%`, `within_2x = 0.4000` (`4/10` within 2x).

**Honest reading**: The Random Forest outperforms the planner-cost baseline on log-scale R2 (`0.9244` vs `0.8028`), MedAPE (`42.02%` vs `58.73%`), and within-2x accuracy (`0.7403` vs `0.5556`) under `GroupKFold`, and reaches `60%` within-2x on unseen hold-out shapes. However, `total_cost` accounts for `89.33%` (`0.893278`) of feature importance (`startup_cost` is `0.063843`), so the model acts largely as a calibrated planner-cost regressor rather than a deep operator-cost simulator. It under-predicts certain unseen join/aggregation plans (e.g., `left_join_having` ratio `0.248`, `distinct_order_by` ratio `0.343`), and PostgreSQL `total_cost` units are relative I/O+CPU units, not milliseconds.

## Recommendation Logic and Validation

`backend/app/recommendations.py` applies deterministic rules over the `EXPLAIN` tree and catalog metadata (`pg_class.reltuples`, `pg_index`):

- **Selective sequential scans (`index_suggestion` / `sequential_scan`)**: Flags `Seq Scan` with a `Filter` on tables with `>= 10,000` estimated rows when filtered output is `< 5%` of table rows (adjusting for parallel `Gather` worker estimates). Parses simple `AND`-ed equality/range filters, parameter comparisons (`$N`), and correlated outer column references (up to `3` columns, equality first), suppresses suggestions already covered by an existing index prefix, and merges overlapping generic `sequential_scan` cards when a concrete `index_suggestion` is produced.
- **Expensive sorts (`expensive_sort`)**: Flags `Sort` nodes over `>= 50,000` estimated rows or disk spills (`external` sort method), distinguishing Top-N (`Limit` above `Sort`) from full sorts.
- **Nested loop issues (`nested_loop_issue`)**: Flags `Nested Loop` joins with `>= 1,000` outer rows or an inner `Seq Scan` (suppressed when an `index_suggestion` covers that inner relation).
- **Large result sets (`large_result_set`)**: Flags root `Plan Rows > 100,000`.
- **Row-estimate mismatch (`row_estimate_mismatch`)**: Run on `EXPLAIN ANALYZE` output only; flags nodes with `>= 10x` estimated vs. actual row difference where actual rows `>= 1,000`.

### Measured Index Validation (`database/verify_index_suggestions.py`)

Testing the first, middle, and last variants across all 20 catalog templates (`60` queries total) inside rolled-back transactions (`CREATE INDEX` + `ANALYZE` + `EXPLAIN ANALYZE` + `ROLLBACK`):

- `15` queries received index suggestions; `45` received `no suggestion`
- `11` helped (index used and median execution time reduced by `>= 20%`)
- `4` had `no effect` (`q02 v0` not adopted due to low `LIMIT 10` cost; `q11 v0`, `q12 v0`, `q13 v0` used the index while runtime remained dominated by the unindexed join table)
- `0` made performance worse

Coverage limitation: this validation checks single-query speedups across 60 sampled catalog queries and does not measure index write amplification, storage footprint, or multi-query workload trade-offs. QuerySage outputs text advice only and never creates indexes.

## API Reference

| Method & Path | Purpose |
|---|---|
| `GET /health` | Returns backend status, live `SELECT 1` database check, and model load status |
| `GET /examples` | Returns the 20 catalog templates with 3 rendered variants each (`first`, `middle`, `last`) |
| `POST /analyze` | Validates SQL, runs `EXPLAIN`, extracts features, predicts runtime, and returns recommendations |
| `POST /benchmark` | Runs `analyze`, checks `MAX_BENCHMARK_COST`, and executes 1 warm-up + 3 measured `EXPLAIN ANALYZE` runs |
| `GET /model/metrics` | Returns `ml/model_metrics.json` plus `holdout` from `ml/holdout_results.json` when present |

Errors return `{"error": {"code": "...", "message": "..."}}` (`400 invalid_sql`, `408 query_timeout`, `422 too_expensive`, `429 benchmark_busy`, `503 database_unavailable`, `503 model_unavailable`, `500 internal_error`).

Example `POST /analyze` (`plan` trimmed):

```json
// Request
{"sql": "SELECT * FROM orders WHERE customer_id = 150"}

// Response
{
  "query_id": "7a3eb8fd3bae",
  "sql": "SELECT * FROM orders WHERE customer_id = 150",
  "predicted_time_ms": 26.5,
  "estimated_total_cost": 11317.17,
  "bottleneck_count": 1,
  "prediction_warning": null,
  "prediction_note": "estimate from a Random Forest trained on this schema's benchmark data, not a guaranteed execution time",
  "recommendations": [
    {
      "rule_id": "index_suggestion",
      "severity": "high",
      "issue": "Missing index on orders(customer_id) causes a full sequential scan for selective filter (customer_id = 150).",
      "suggestion": "Consider creating an index on orders(customer_id) because the filter selects ~40 of 500,000 rows."
    }
  ]
}
```

Example `POST /benchmark` (`plan` and `actual_plan` trimmed):

```json
{
  "query_id": "7a3eb8fd3bae",
  "predicted_time_ms": 26.5,
  "actual_time_ms": 24.209,
  "run_times_ms": [23.439, 24.209, 30.155],
  "warmup_time_ms": 36.467,
  "prediction_error_ms": 2.291,
  "abs_error_ms": 2.291,
  "error_pct": 9.46,
  "ratio": 1.0946,
  "planning_time_ms": 0.226,
  "actual_rows": 250,
  "shared_hit_blocks": 2336,
  "shared_read_blocks": 5373,
  "runtime_recommendations": []
}
```

## Safety Model

1. **AST Validation (`backend/app/validator.py`)**: `sqlglot` (`postgres` dialect) permits a single `SELECT` / `WITH ... SELECT` / set-operation query up to `5000` characters and blocks DDL/DML, `SELECT INTO`, `FOR UPDATE`/`FOR SHARE`, system schemas (`pg_catalog`, `information_schema`, `pg_*`), and disallowed functions (`pg_sleep*`, `pg_advisory*`, `pg_read*`, `pg_ls*`, `lo_*`, `dblink*`, `query_to_xml*`, `xpath*`, `set_config`, sequence mutators, etc.).
2. **Database Role Isolation**: Backend queries connect as `qs_readonly`, which has only `CONNECT`, `USAGE`, and `SELECT` privileges plus `default_transaction_read_only = on`.
3. **Connection & Timeout Guards**: Every backend connection sets `default_transaction_read_only=on` and `statement_timeout` (`STATEMENT_TIMEOUT_MS=30000` for analyze, `BENCHMARK_TIMEOUT_MS=15000` for benchmark).
4. **Cost Cap & Concurrency Lock**: `POST /benchmark` rejects plans with `estimated_total_cost > MAX_BENCHMARK_COST` (`2000000`) before executing and uses a non-blocking `threading.Lock` so at most one benchmark runs at a time.

## Installation

Prerequisites: Python 3.11+, Node.js 18+, Docker (or PostgreSQL 16).

1. Start PostgreSQL 16 (mapped to port `5433` so default port `5432` stays free):

```bash
docker compose up -d
```

2. Create the backend virtual environment, install dependencies, and configure `.env`:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
cd ..
```

3. Seed the `querysage` database and create the `qs_readonly` role:

```bash
backend\.venv\Scripts\python database/setup_db.py
```

4. Install frontend dependencies and configure `frontend/.env`:

```bash
cd frontend
npm install
copy .env.example .env
cd ..
```

## Running

Start the backend (`http://127.0.0.1:8000`):

```bash
cd backend
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the frontend (`http://localhost:5173`):

```bash
cd frontend
npm run dev
```

Regenerate the benchmark dataset and retrain the model (optional):

```bash
backend\.venv\Scripts\python ml/generate_dataset.py
backend\.venv\Scripts\python ml/train_model.py
```

## Testing

```bash
backend\.venv\Scripts\pytest tests/ -v
backend\.venv\Scripts\python database/check_workload.py
backend\.venv\Scripts\python database/check_analyzer.py
backend\.venv\Scripts\python database/verify_index_suggestions.py
cd frontend
npm run build
```

## Limitations and Future Improvements

- Trained on a single 4-table e-commerce schema and one local Docker PostgreSQL instance; timings do not generalize across different schemas, data scales, or hardware without retraining.
- `RandomForestRegressor` relies heavily on `total_cost` (`0.893278` importance) and under-predicts some unseen join and aggregation shapes; adding tree-structure or per-operator cost features could improve out-of-template generalization.
- Index suggestions inspect single queries independently rather than recommending a global index budget across a full query workload.
- Future improvements: multi-schema onboarding, operator-level execution time modeling, and workload-wide index selection under a storage/write budget.

## Screenshots

- Dashboard overview: ![Dashboard](docs/screenshots/dashboard.png)
- Plan analysis and recommendations: ![Analysis](docs/screenshots/analysis.png)
- Benchmark comparison: ![Benchmark](docs/screenshots/benchmark.png)
- Model information and hold-out results: ![Model](docs/screenshots/model.png)
