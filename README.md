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

## Verification

Run the workload check as `qs_readonly`:

```bash
backend\.venv\Scripts\python database/check_workload.py
```

Run tests:

```bash
backend\.venv\Scripts\pytest tests/ -v
```
