# Smart Expense Auditor System

Expense claim intake and audit for employees and managers.

**Stack:** React, FastAPI, PostgreSQL

**Principle:** AI explains, rules decide.

## Setup

Python 3.11+ is required.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

## Database Setup (PostgreSQL)

Create the database (adjust user/password for your local install):

```powershell
psql -U postgres -c "CREATE DATABASE expense_auditor;"
```

Set `DATABASE_URL` in `backend/.env` using the required `postgresql+psycopg://` dialect:

```
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/expense_auditor
```

Initialize the five tables from `backend/` (safe to run multiple times; `create_all` skips existing tables and does not alter columns):

```powershell
# from backend/, with the venv active
python -m scripts.init_db
```

If you own a local database with leftover experimental tables and want a clean reset, drop and recreate it manually (never auto-dropped by the app):

```powershell
psql -U postgres -c "DROP DATABASE IF EXISTS expense_auditor;"
psql -U postgres -c "CREATE DATABASE expense_auditor;"
```

Start the API from `backend/` with the venv active:

```powershell
# from backend/, with the venv active
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health check (process only, works with DB stopped): `http://127.0.0.1:8000/health`
- Database health check: `http://127.0.0.1:8000/health/db`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

If port `8000` is already in use, run temporarily with `--port 8001` (and update `VITE_API_BASE_URL` later in the frontend).

Run backend tests from `backend/`:

```powershell
pytest
```

Later tickets start the UI:

```powershell
# from frontend/
npm install
npm run dev
```
