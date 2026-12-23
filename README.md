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

Start the API from `backend/` with the venv active (`.env` is optional until PROJ-103):

```powershell
# from backend/, with the venv active
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/health`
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
