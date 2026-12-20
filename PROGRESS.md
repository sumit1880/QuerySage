# QuerySage Progress

## Status

- [x] PostgreSQL 16 environment (`docker-compose.yml` on port 5433), deterministic seed data (`50k` customers, `10k` products, `500k` orders, `1.25M` order_items), PK-only indexes, and `qs_readonly` role
- [x] 20-template query catalog (`240` variants) and workload verification (`database/check_workload.py`)
- [x] AST SQL validator (`sqlglot`), read-only `EXPLAIN` runner, 20-feature extractor (`FEATURE_NAMES`), and rule-based recommendation engine (`backend/app/`)
- [x] Offline transactional index verification (`database/verify_index_suggestions.py`: `11` helped, `4` no effect, `0` worse across `15` suggestions)
- [x] Benchmark dataset (`ml/benchmark_data.csv`, `720` rows across `3` index states) and Random Forest regressor (`ml/random_forest_model.joblib`, `GroupKFold` `R2_log=0.9244`, `within_2x=0.7403`)
- [x] 10-query non-catalog hold-out evaluation (`ml/holdout_eval.py`, `MedAPE=51.64%`, `within_2x=0.6000`)
- [x] FastAPI REST API (`/health`, `/examples`, `/analyze`, `/benchmark`, `/model/metrics`) with structured error handling, cost cap, timeouts, and single-flight benchmark lock
- [x] React + TypeScript + Tailwind + Recharts single-page dashboard (`frontend/src/`)
- [x] Automated test suite (`tests/`) and documentation (`README.md`, `database/README.md`)

## Known Limitations

- Predictions apply only to the seeded e-commerce schema and local PostgreSQL 16 hardware profile; planner cost extrapolation above `697966.58` triggers a reliability warning.
- Model importance is dominated by `total_cost` (`0.893278`), leading to under-prediction on some unseen join and aggregation shapes (`LEFT JOIN ... HAVING`, `DISTINCT`, `BETWEEN` join + `LIMIT`).
- Rule-based index suggestions evaluate one query at a time without modeling write overhead across a combined workload.
- Suggestions are text-only; QuerySage never creates indexes automatically.
