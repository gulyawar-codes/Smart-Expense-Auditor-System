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

Initialize the five tables and seed employees and policy limits from `backend/` (both commands are safe to run multiple times; `create_all` skips existing tables and does not alter columns):

```powershell
# from backend/, with the venv active
python -m scripts.init_db
python -m scripts.seed
```

Seeded sample accounts (7 employees, 15 policy limits):

| id | name | email | grade | department |
| --- | --- | --- | --- | --- |
| 1 | System Actor | `system@company.com` | MANAGER | SYSTEM |
| 101 | Ananya Rao | `e101@company.com` | JUNIOR | Engineering |
| 102 | Rahul Mehta | `e102@company.com` | JUNIOR | Sales |
| 103 | Priya Nair | `e103@company.com` | SENIOR | Engineering |
| 104 | Vikram Shah | `e104@company.com` | SENIOR | Finance |
| 201 | Meera Kapoor | `e201@company.com` | MANAGER | Finance |
| 202 | Arjun Iyer | `e202@company.com` | MANAGER | Engineering |

`system@company.com` is reserved for system audit log entries.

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
- Login endpoint: `POST http://127.0.0.1:8000/api/auth/login`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

Test email login against the seeded database:

```powershell
curl -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"e102@company.com\"}"
curl -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"e201@company.com\"}"
curl -i -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"nobody@company.com\"}"
```

Submit a claim, then list, review, and read the audit log. Read APIs require `viewer_id`. Review requires a manager id, `APPROVE` or `REJECT`, and a note:

```powershell
curl -X POST http://127.0.0.1:8000/api/claims -H "Content-Type: application/json" -d "{\"employee_id\":102,\"raw_text\":\"UBER TRIP #1200 - 2026-12-04 - Total INR 1,200.00\"}"
curl "http://127.0.0.1:8000/api/claims?employee_id=102&viewer_id=102"
curl "http://127.0.0.1:8000/api/claims?status=FLAGGED_FOR_AUDIT&viewer_id=201"
curl "http://127.0.0.1:8000/api/claims/CLAIM_ID?viewer_id=201"
curl -X PATCH http://127.0.0.1:8000/api/claims/CLAIM_ID/review -H "Content-Type: application/json" -d "{\"manager_id\":201,\"decision\":\"REJECT\",\"note\":\"Split bill to dodge cap\"}"
curl "http://127.0.0.1:8000/api/claims/CLAIM_ID/audit-log?viewer_id=201"
```

Replace `CLAIM_ID` with the id returned by submit. A manager can also submit from `/manager` and then try to review that claim; the UI and API both block self-review.

Review has no row lock. Two managers deciding the same flagged claim at the same moment can race. The second request should still receive `409` after the first decision commits, but overlapping transactions are not serialized.

If leftover claims from earlier rehearsals remain, identical sample receipts can flag as duplicates. Clear those rows before a demo or a full pytest run.

If port `8000` is already in use, run temporarily with `--port 8001` (and update `VITE_API_BASE_URL` later in the frontend).

## Receipt OCR (optional)

Pasted receipt text always works. Image upload needs Tesseract OCR on Windows:

1. Install Tesseract from the UB Mannheim build, or `winget install UB-Mannheim.TesseractOCR`.
2. Set `TESSERACT_CMD` in `backend/.env`, for example:
   ```
   TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
   UPLOAD_DIR=uploads
   MAX_UPLOAD_MB=10
   ```
3. If Tesseract is missing, paste the receipt text instead of uploading an image. PDFs with a text layer do not need Tesseract. Scanned PDFs with no text layer should be pasted as text.

Run backend tests from `backend/`:

```powershell
pytest
```

## Frontend Setup (React + Vite)

Node.js 18+ is required.

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`. Set `VITE_API_BASE_URL` in `frontend/.env` (default `http://127.0.0.1:8000`; update it if you run the API on a different port).

Demo login accounts:

- Employee (`/employee`): `e102@company.com`
- Manager (`/manager`): `e201@company.com`
