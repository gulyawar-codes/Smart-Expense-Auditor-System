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

Later tickets start the API and UI:

```powershell
# from backend/, with the venv active
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
# from frontend/
npm install
npm run dev
```
