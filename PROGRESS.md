# QuerySage Progress

## Foundation and Data

- [x] Environment verified (Python 3.13, Node 24, npm 11, PostgreSQL 16 via Docker on port 5433)
- [x] Project skeleton and repository setup
- [x] FastAPI backend with config, psycopg connection helper, and `/health` endpoint
- [x] Vite + React + TypeScript + Tailwind frontend displaying live `/health` status
- [x] Database schema (`customers`, `products`, `orders`, `order_items`) with PK-only indexes and `qs_readonly` role
- [x] Idempotent `database/setup_db.py` and deterministic `database/seed.sql` (50k / 10k / 500k / 1.25M rows)
- [x] Query catalog (`backend/app/query_catalog.py`) with 20 templates and 12 variants each
- [x] Workload verification (`database/check_workload.py`) across all 240 query variants
- [x] Pytest suite (`tests/test_health.py`, `tests/test_catalog.py`)

## Plan Analyzer and Recommendations

- [x] `sqlglot` AST SQL validator (`backend/app/validator.py`)
- [x] Read-only EXPLAIN / EXPLAIN ANALYZE runner and catalog metadata helpers (`backend/app/explain.py`)
- [x] Plan tree traversal and pre-execution feature extractor (`backend/app/plan_features.py`)
- [x] Rule-based advisor and index suggestion generator (`backend/app/recommendations.py`, `backend/app/schemas.py`)
- [x] Analyzer entrypoint (`backend/app/analyzer.py`)
- [x] Catalog analyzer verification (`database/check_analyzer.py`) across all 240 variants
- [x] Unit and integration tests with captured EXPLAIN fixtures (`tests/fixtures/`, `tests/test_*.py`)
- [x] Recommendation merging, 5% selectivity threshold, correlated subquery filter parsing, and hardened function denylist
- [x] Offline transactional index verification (`database/verify_index_suggestions.py`) across sample catalog variants
