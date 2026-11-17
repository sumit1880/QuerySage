# QuerySage

A SQL performance advisor. Paste a query, get execution plan analysis and optimization suggestions.

## Prerequisites

- Python 3.11+
- Node 18+
- PostgreSQL 16

## Setup

### Database

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd ../database
python setup_db.py
```

### Backend

```bash
cd backend
cp .env.example .env
.venv\Scripts\activate
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
