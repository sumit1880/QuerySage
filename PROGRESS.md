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
