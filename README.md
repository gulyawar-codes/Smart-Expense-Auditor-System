# Smart Expense Auditor System

Expense claim intake and audit for employees and managers.

**Stack:** React, FastAPI, PostgreSQL

**Principle:** AI explains, rules decide.

## Architecture

The app has four layers:

1. **React** — employee and manager screens. The UI calls FastAPI over HTTP and never opens a database connection.
2. **FastAPI** — thin routers for login, claims, review, audit history, and reports.
3. **Policy and AI adapters** — receipt parsing, optional OCR, five claimed-value rules, five receipt cross-check rules, risk scoring, the claim state machine, and audit summaries. Rules decide status. AI only reads receipts and writes explanations.
4. **PostgreSQL** — employees, policy limits, receipt uploads, expense claims, audit flags, and the claim audit log.

```mermaid
flowchart TD
  User[Employee or Manager] --> React[React UI]
  React --> FastAPI[FastAPI]
  FastAPI --> Adapters[Policy and AI adapters]
  Adapters --> Postgres[(PostgreSQL)]
  FastAPI --> Reports[Read-only reports]
  Reports --> Postgres
```

Full design: [docs/PROJ_Expense_Auditor_Architecture.html](docs/PROJ_Expense_Auditor_Architecture.html)

Roadmap and implementation plans:

- [docs/PROJ_Expense_Auditor_Roadmap.html](docs/PROJ_Expense_Auditor_Roadmap.html)
- [docs/PROJ-100_E01_Platform_Foundation_Implementation_Plan.md](docs/PROJ-100_E01_Platform_Foundation_Implementation_Plan.md)
- [docs/PROJ-200_E02_Intake_Parsing_Policy_Engine_Implementation_Plan.md](docs/PROJ-200_E02_Intake_Parsing_Policy_Engine_Implementation_Plan.md)
- [docs/PROJ-300_E03_Workflow_Audit_React_UI_Implementation_Plan.md](docs/PROJ-300_E03_Workflow_Audit_React_UI_Implementation_Plan.md)
- [docs/PROJ-400_E04_Analytics_Hardening_Demo_Implementation_Plan.md](docs/PROJ-400_E04_Analytics_Hardening_Demo_Implementation_Plan.md)

## Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL
- Optional: Tesseract OCR for image receipts
- Optional: Gemini API key for `AI_MODE=gemini`

## Claim submission

Claim intake keeps three layers:

1. **Claimed values** — merchant, date, amount, category, No. of people, and description. These are what the employee submits.
2. **Receipt evidence** — file, hash, OCR text, and the parser’s extracted values, stored on the server.
3. **PolicyEngine** — five rules on claimed values, plus receipt cross-check rules.

The browser never sends trusted parsed values. The server parses, stores the result, and uses that stored result at submit time.

1. Upload a `.jpg`, `.jpeg`, `.png`, `.webp`, or `.pdf` receipt. Click **Read receipt**.
2. `POST /api/receipts/parse` saves the file, hashes it, extracts text, and parses merchant, date, amount, and category.
3. If parse succeeds, the form pre-fills those fields. If parse fails, the file is kept, the API returns `200` with a warning, and the employee types the fields.
4. The employee reviews the fields, sets **No. of people**, and submits.
5. `POST /api/claims` sends `receipt_id` plus claimed fields. The server loads the stored receipt, copies claimed values onto the claim, then runs policy rules.

Paste text is not shown on the employee or manager submit forms. Backend tests can still parse receipt text through the JSON parse endpoint. If **Read receipt** is clicked with no file, the form shows: `Attach a receipt file before reading the receipt.`

Categories: Cab or fuel (`CAB_FUEL`), Food (`FOOD`), Client Lunch/Dinner (`CLIENT_MEAL`), Certification & Training (`TRAINING`), Business (`BUSINESS`), Miscellaneous (`MISC`). Caps are per person.

Existing rules on claimed values: `CATEGORY_CAP`, `DUPLICATE_CLAIM`, `SPLIT_TRANSACTION`, `WEEKEND_SPEND`, `RESTRICTED_ITEM`.

Receipt rules, only when a receipt is attached:

| Rule | When it fires | Severity | Weight |
| --- | --- | --- | --- |
| `AMOUNT_MISMATCH` | claimed amount ≠ parsed amount | HIGH | 40 |
| `DATE_MISMATCH` | claimed date ≠ parsed date | HIGH | 35 |
| `MERCHANT_MISMATCH` | normalized merchant names differ | MEDIUM | 20 |
| `CATEGORY_MISMATCH` | claimed category ≠ parsed category | LOW | 10 |
| `RECEIPT_UNVERIFIED` | receipt saved, parse failed | MEDIUM | 25 |

If parse failed, mismatch rules are skipped and `RECEIPT_UNVERIFIED` fires. Score stays `min(100, sum of weights)`. Score 0 → `AUTO_APPROVED`. Score > 0 → `FLAGGED_FOR_AUDIT`. Claim detail shows claimed values beside receipt values.

Full task: [PROJ-407 in the E04 plan](docs/PROJ-400_E04_Analytics_Hardening_Demo_Implementation_Plan.md).

## Backend setup

From the repo root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` for your local PostgreSQL password. Do not commit `.env`.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL URL. Use the `postgresql+psycopg://` dialect. Example: `postgresql+psycopg://postgres:postgres@localhost:5432/expense_auditor` |
| `AI_MODE` | `offline`, `gemini`, `groq`, or `ollama`. Demo-safe default is `offline`. |
| `GEMINI_API_KEY` | Required only when `AI_MODE=gemini`. Leave empty for offline demos. |
| `CORS_ORIGINS` | Comma-separated React origins. Default: `http://localhost:5173,http://127.0.0.1:5173` |
| `TESSERACT_CMD` | Full path to `tesseract.exe` when OCR is installed. |
| `UPLOAD_DIR` | Folder for uploaded receipts. Default: `uploads` |

`GEMINI_MODEL`, `API_HOST`, `API_PORT`, and `MAX_UPLOAD_MB` are also listed in `.env.example`.

### AI_MODE

| Value | Behavior |
| --- | --- |
| `offline` | Regex parser and template summaries. Use this for demos and pytest. |
| `gemini` | Gemini parser and summarizer when `GEMINI_API_KEY` is set. Invalid or failed AI output falls back to regex and the template summary. |
| `groq` | Not wired this week. The API uses the regex parser. |
| `ollama` | Not wired this week. The API uses the regex parser. |

Restart the API after changing `AI_MODE`.

## Database setup

Create the database. Adjust the user if your local install is different:

```powershell
psql -U postgres -c "CREATE DATABASE expense_auditor;"
```

Set `DATABASE_URL` in `backend/.env`, then initialize tables and seed from `backend/` with the venv active:

```powershell
python -m scripts.init_db
python -m scripts.seed
```

Both commands are safe to run more than once. `init_db` creates missing tables and adds hybrid claim columns when they are absent. Seed remaps retired categories onto the six current types.

If you own the local database and leftover demo claims would confuse totals, reset it:

```powershell
psql -U postgres -c "DROP DATABASE IF EXISTS expense_auditor;"
psql -U postgres -c "CREATE DATABASE expense_auditor;"
python -m scripts.init_db
python -m scripts.seed
```

Seeded accounts (7 employees, 18 policy limits):

| id | name | email | grade | department |
| --- | --- | --- | --- | --- |
| 1 | System Actor | `system@company.com` | MANAGER | SYSTEM |
| 101 | Ananya Rao | `e101@company.com` | JUNIOR | Engineering |
| 102 | Rahul Mehta | `e102@company.com` | JUNIOR | Sales |
| 103 | Priya Nair | `e103@company.com` | SENIOR | Engineering |
| 104 | Vikram Shah | `e104@company.com` | SENIOR | Finance |
| 201 | Meera Kapoor | `e201@company.com` | MANAGER | Finance |
| 202 | Arjun Iyer | `e202@company.com` | MANAGER | Engineering |

`system@company.com` is reserved for automatic audit-log entries. Demo login uses `e102@company.com` and `e201@company.com`.

Policy caps are per person. Junior food cap is ₹5,000. Junior cab or fuel is allowed on weekends. Junior food is not. `No. of people` is shown for every reimbursement type.

## Start the API

From `backend/` with the venv active:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health: `http://127.0.0.1:8000/health`
- Database health: `http://127.0.0.1:8000/health/db`
- Login: `POST http://127.0.0.1:8000/api/auth/login`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

Test email login:

```powershell
curl -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"e102@company.com\"}"
curl -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"e201@company.com\"}"
```

Report APIs are manager-only and require `viewer_id`:

```powershell
curl "http://127.0.0.1:8000/api/reports/monthly-spend?viewer_id=201"
curl "http://127.0.0.1:8000/api/reports/top-flags?viewer_id=201"
curl "http://127.0.0.1:8000/api/reports/monthly-spend/export?format=csv&viewer_id=201"
```

## Frontend setup

From the repo root, in a second terminal:

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`. `frontend/.env` must set:

```
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Change that URL if the API is not on port 8000.

- Employee home: `/employee`
- Manager home: `/manager`
- Manager analytics: `/manager/analytics`

## Tests

From `backend/` with the venv active:

```powershell
pytest
```

Database tests skip if PostgreSQL is down. Seed the database before running the full suite. Rule, state-machine, and parser tests force `AI_MODE=offline` and do not need a Gemini key.

## Receipt OCR (optional)

1. Install Tesseract, for example `winget install UB-Mannheim.TesseractOCR`.
2. Set `TESSERACT_CMD` in `backend/.env`, for example `C:\Program Files\Tesseract-OCR\tesseract.exe`.
3. Restart the API.

PDFs with a text layer do not need Tesseract. If a scan cannot be read, attach the file and enter the claim details manually.

## Demo script

Use a clean database if leftover claims from earlier runs would change duplicate or split results. Keep `AI_MODE=offline` for the first full pass. Upload a receipt PDF or image in the UI.

Use a weekday date such as `2026-12-04` (Friday). Junior meals on a weekend also trigger the weekend rule.

### Scenario 1 — weekday cab auto-approves

1. Log in as `e102@company.com`.
2. Upload a receipt whose extracted text is:

```
UBER TRIP weekday - 2026-12-04 - Total INR 1,200.00
```

3. Confirm the pre-filled fields, keep **No. of people** at 1, and submit.
4. Expect `AUTO_APPROVED`, risk score `0`, and no summary required.

### Scenario 2 — split meals flag the second claim

1. Stay logged in as `e102@company.com`.
2. Upload a receipt whose extracted text is the first meal:

```
TAJ CAFE - 2026-12-04 - Dinner - Total INR 4,800.00
```

3. Confirm the fields and submit. Expect `AUTO_APPROVED` because ₹4,800 is within the junior food cap of ₹5,000.
4. Upload a second receipt with the same meal on the same day:

```
TAJ CAFE - 2026-12-04 - Dinner - Total INR 4,800.00
```

5. Expect the second claim `FLAGGED_FOR_AUDIT`, `SPLIT_TRANSACTION` in the flags, and a stored summary.

### Scenario 3 — reject, then blocked re-decision

1. Log in as `e201@company.com`.
2. Open the flagged Taj Cafe claim from scenario 2.
3. Reject it with a note, for example `Split bill to dodge cap`.
4. Try to approve the same claim.
5. Expect the second action to be blocked. The audit log shows the reject with actor, note, and time.

### Scenario 4 — offline submit

1. Set `AI_MODE=offline` in `backend/.env` and restart the API.
2. Upload another receipt, for example one whose extracted text is:

```
UBER TRIP weekday - 2026-12-03 - Total INR 1,100.00
```

3. Expect the regex parser to save the claim. If the claim flags, the template summary is stored. The app does not crash.

### Scenario 5 — manager self-approval blocked

1. Stay logged in as `e201@company.com`.
2. Upload a receipt that flags, for example a restricted item:

```
TAJ CAFE - 2026-12-04 - Dinner beer - Total INR 1,200.00
```

3. Try to approve that claim as manager 201.
4. Expect the UI to block the action. The API returns `403`.

### Scenario 6 — analytics export matches JSON

1. Stay logged in as `e201@company.com`.
2. Open `/manager/analytics`.
3. Compare the monthly spend table with:

```
http://127.0.0.1:8000/api/reports/monthly-spend?viewer_id=201
```

4. Download CSV, Excel, and PDF for monthly spend.
5. Expect the CSV figures to match the JSON `total_amount` values. Excel and PDF should show the same totals.

An optional second pass can use `AI_MODE=gemini` if a key exists. The offline pass is the required demo path.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| PostgreSQL is down | Start PostgreSQL, confirm `DATABASE_URL`, then open `http://127.0.0.1:8000/health/db`. |
| CORS error in the browser | `CORS_ORIGINS` must include `http://localhost:5173` and `http://127.0.0.1:5173`. Restart the API after editing `.env`. |
| Tesseract path | Set `TESSERACT_CMD` to the real `tesseract.exe` path. If OCR cannot read the image, attach the file and enter the claim details manually. |
| Port 8000 is in use | Start the API with `--port 8001` and set `VITE_API_BASE_URL=http://127.0.0.1:8001`. |
| Login returns 404 | Run `python -m scripts.seed` from `backend/`. |
| Demo totals look wrong | Leftover claims from earlier runs can change duplicate, split, and spend totals. Reset the database only if you own it, then seed again. |
