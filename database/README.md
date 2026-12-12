# Database

PostgreSQL 16 database (`querysage`) for QuerySage workload analysis.

## Indexes

Only primary keys are indexed (`customers_pkey`, `products_pkey`, `orders_pkey`, `order_items_pkey`).
The following columns are intentionally unindexed so the planner produces a mix of sequential scans, hash joins, nested loops, and sorts:

- `orders.customer_id`
- `orders.status`
- `orders.order_date`
- `order_items.order_id`
- `order_items.product_id`
- `customers.city`
- `products.category`

The query optimizer is left at default settings.

## Setup

Copy `backend/.env.example` to `backend/.env` and set credentials, then run:

```bash
docker compose up -d
backend/.venv/Scripts/python database/setup_db.py
```

The setup script creates the `querysage` database if missing, applies `schema.sql` and `seed.sql`, configures the `qs_readonly` role, and runs `VACUUM ANALYZE`.

## Recommendation Thresholds

The analyzer rules in `backend/app/recommendations.py` use these default thresholds:

- Sequential scan: table `>= 10,000` estimated rows and filtered output `< 5%` of table rows (parallel scans adjust per-worker estimates using the parent `Gather` or worker count, and mark `"parallel": true` in evidence). Severity scales as `< 0.1%` on `>= 50k` rows (`high`), `0.1% - 1%` (`medium`), and `1% - 5%` (`low`). Generic `sequential_scan` findings are suppressed when a concrete `index_suggestion` is produced for the same scan node.
- Expensive sort: estimated sort input `>= 50,000` rows or disk spill (`external` sort method in analyzed plans).
- Nested loop issue: outer estimated rows `>= 1,000` or an inner `Seq Scan`.
- Large result set: root estimated rows `> 100,000`.
- Row-estimate mismatch (analyzed plans only): `>= 10x` difference between estimated and actual rows where actual rows `>= 1,000`.

