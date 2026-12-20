# QuerySage

SQL performance advisor for PostgreSQL. Inspects execution plans, runs workload analysis, and surfaces query tuning insights.

## Prerequisites

- Python 3.11+
- Node 18+
- Docker (for local PostgreSQL 16) or a PostgreSQL 16 instance

## Setup

### 1. Start PostgreSQL

```bash
docker compose up -d
```

The compose file runs PostgreSQL 16 on port `5433` with database `querysage`.

### 2. Backend and Database

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
cd ..
backend\.venv\Scripts\python database/setup_db.py
```

`setup_db.py` creates the `querysage` database if missing, applies `database/schema.sql` and `database/seed.sql`, creates the `qs_readonly` role, and runs `VACUUM ANALYZE`.

### 3. Run the Backend

```bash
cd backend
.venv\Scripts\uvicorn app.main:app --reload
```

Verify health at `http://localhost:8000/health`.

### 4. Run the Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

## How Analysis Works

1. **Validation (`backend/app/validator.py`)**: Parses SQL with `sqlglot` (`postgres` dialect) to allow only a single read-only `SELECT` (including CTEs and set operations), rejecting DDL/DML, `SELECT INTO`, row locks, system schemas (`pg_catalog`, `information_schema`, `pg_*`), and unsafe functions. PostgreSQL enforces read-only execution and `statement_timeout` via the `qs_readonly` role.
2. **Plan Capture (`backend/app/explain.py`)**: Runs `EXPLAIN (FORMAT JSON)` (and optional `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON)`) and fetches table row estimates and existing index metadata from PostgreSQL system catalogs.
3. **Feature Extraction (`backend/app/plan_features.py`)**: Traverses the plan tree once to extract cost, row, depth, join, scan, sort, aggregate, limit, gather, and subplan features from pre-execution fields only.
4. **Recommendations (`backend/app/recommendations.py`, `backend/app/analyzer.py`)**: Applies rule checks for selective sequential scans, index suggestions (including outer/parameter references in correlated subqueries), expensive sorts, nested loop issues, large result sets, and (on analyzed plans) row-estimate mismatches. Overlapping findings are merged so each `(rule, relation, columns)` appears at most once.
5. **Offline Index Verification (`database/verify_index_suggestions.py`)**: Tests suggested indexes inside a rolled-back transaction (`CREATE INDEX` + `ANALYZE` + `EXPLAIN ANALYZE` + `ROLLBACK`) to confirm planner adoption and speedup without modifying the database schema.

## Execution Time Prediction (ML Pipeline)

- **Dataset (`ml/benchmark_data.csv`)**: 720 runs covering all 240 catalog queries across three index states (`pk_only`, `fk`, `fk_plus_filters`). Pre-execution plan features (`FEATURE_NAMES`) are extracted via `EXPLAIN (FORMAT JSON)`; the target is the median `Execution Time` (ms) over three measured `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON)` runs after one warm-up run.
- **Model & Evaluation (`ml/train_model.py`, `backend/app/predictor.py`)**: `RandomForestRegressor` (`n_estimators=200`, `min_samples_leaf=2`, `random_state=42`) trained on `log1p(execution_time_ms)` and evaluated with 5-fold `GroupKFold` grouped by `template_id` so no query template appears in both train and test folds.

| Model (5-fold GroupKFold) | MAE (ms) | RMSE (ms) | R2 (ms) | R2 (log) | MedAPE (%) | Within 2x |
|---|---|---|---|---|---|---|
| Random Forest | 42.195 | 93.699 | 0.3836 | 0.9244 | 42.02% | 0.7403 |
| Linear Cost Baseline | 42.552 | 91.405 | 0.4134 | 0.8028 | 58.73% | 0.5556 |
| Median Baseline | 72.446 | 128.892 | -0.1665 | -0.0886 | 87.72% | 0.2653 |

### Hold-Out Evaluation (10 Non-Catalog Queries)

Catalog templates are evaluated in-sample via grouped cross-validation, whereas the hold-out check (`ml/holdout_eval.py`) tests 10 unseen query patterns (`LEFT JOIN ... HAVING`, `EXISTS`, `DISTINCT`, `OFFSET ... LIMIT`, `UNION ALL`, nested `FROM` aggregates, etc.) that were never used for training:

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

Summary: Random Forest `MedAPE = 51.64%`, `within_2x = 0.6000` vs. Linear Cost Baseline `MedAPE = 53.12%`, `within_2x = 0.4000`.

Note: PostgreSQL planner cost units (`total_cost`) are relative cost estimates, not milliseconds. Predictions apply only to this e-commerce schema and hardware profile, are estimates rather than guarantees, and trigger an extrapolation warning when `total_cost` exceeds the training range maximum (`697966.58`).

Regenerate the dataset and model:

```bash
backend\.venv\Scripts\python ml/generate_dataset.py
backend\.venv\Scripts\python ml/train_model.py
```

## API

Start the backend:

```bash
cd backend
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Endpoints:

- `GET /health` — returns backend, PostgreSQL (`SELECT 1`), and model availability (`{"status":"ok","database":"ok","model":"ok"}`).
- `GET /examples` — returns the 20 catalog templates with 3 variants each (`first`, `middle`, `last`).
- `POST /analyze` — validates SQL, runs `EXPLAIN (FORMAT JSON)`, extracts features, predicts execution time, and generates recommendations.
- `POST /benchmark` — runs `analyze` first, rejects plans exceeding `MAX_BENCHMARK_COST` (`422 too_expensive`), enforces a single concurrent benchmark (`429 benchmark_busy`), and runs 1 warm-up + 3 measured `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON)` executions.
- `GET /model/metrics` — returns `ml/model_metrics.json`.

Safety model: AST SQL validation (`sqlglot`), dedicated read-only PostgreSQL role (`qs_readonly`), explicit `default_transaction_read_only = on`, per-connection `statement_timeout` (`STATEMENT_TIMEOUT_MS` / `BENCHMARK_TIMEOUT_MS`), single-flight `threading.Lock` on `/benchmark`, and a pre-execution cost cap (`MAX_BENCHMARK_COST`).

Example `POST /analyze` request and response (with `plan` trimmed):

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
      "suggestion": "Consider creating an index on orders(customer_id) because the filter selects ~40 of 500,000 rows."
    }
  ]
}
```

Example `POST /benchmark` response fields for the same query:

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

## Verification

Run the workload check as `qs_readonly`:

```bash
backend\.venv\Scripts\python database/check_workload.py
```

Run the analyzer check across all 240 catalog variants:

```bash
backend\.venv\Scripts\python database/check_analyzer.py
```

Verify index suggestions inside rolled-back transactions:

```bash
backend\.venv\Scripts\python database/verify_index_suggestions.py
```

Run tests:

```bash
backend\.venv\Scripts\pytest tests/ -v
```
