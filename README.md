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

| Model (5-fold GroupKFold) | MAE (ms) | RMSE (ms) | R2 (ms) | R2 (log) | MedAPE (%) |
|---|---|---|---|---|---|
| Random Forest | 42.195 | 93.699 | 0.3836 | 0.9244 | 42.02% |
| Linear Cost Baseline | 42.552 | 91.405 | 0.4134 | 0.8028 | 58.73% |
| Median Baseline | 72.446 | 128.892 | -0.1665 | -0.0886 | 87.72% |

Note: PostgreSQL planner cost units (`total_cost`) are relative cost estimates, not milliseconds. Predictions apply only to this e-commerce schema and hardware profile and are estimates rather than guarantees.

Regenerate the dataset and model:

```bash
backend\.venv\Scripts\python ml/generate_dataset.py
backend\.venv\Scripts\python ml/train_model.py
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
