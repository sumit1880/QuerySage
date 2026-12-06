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
