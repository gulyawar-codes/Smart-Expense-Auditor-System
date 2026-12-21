Smart Corporate Expense Auditor & Fraud Policy Engine
# PROJECT DESCRIPTION
The Smart Corporate Expense Auditor is a web application with a Python (FastAPI) backend and a basic React frontend UI that helps a company check employee expense claims quickly and fairly. It reads messy receipt text, checks it against company spending policies, flags suspicious claims, and keeps a full record of who approved or rejected what.

The system tackles real-world finance problems like:

Checking receipts by hand

Enforcing role-based spending limits

Catching split-bill and duplicate claims

Flagging weekend and restricted-item spending

Tracking approvals with a proper audit trail

Explaining flagged claims in plain English

**Key idea: AI explains, rules decide.** AI is only used to read receipts and write short summaries. The actual approve/flag decisions come from clear, testable Python rules, so every result can be explained and audited.

This project is designed to practice real backend engineering topics:

Rule-based business logic

State-driven workflows

Layered, extensible architecture

Database design and transactions

External AI API integration (with an offline fallback)

Audit logging

# BUSINESS PROBLEM STATEMENT
In most companies, finance teams review hundreds of expense claims every week and run into issues like:

Receipts come in as messy, unstructured text

Manual checking is slow and error-prone

Spending limits differ by employee grade and are hard to enforce

Employees split one big bill into smaller bills to stay under the cap

The same claim is submitted twice on different dates

Weekend and personal-looking expenses slip through

Nobody knows who approved a claim, or why

Approvers can end up approving their own claims

Reviewers have to dig through details to understand why a claim looks suspicious

This application fixes these by automating the checks and keeping a clear, tamper-proof record.

# USER ROLES
## 1. Employee
Anyone who submits expense claims.

**Permissions**

Submit a claim (pasted receipt text)

View own claims and their status

View flags and the AI summary on own claims
## 2. Manager / Auditor
A finance/manager-grade user who reviews flagged claims.

**Permissions**

View all flagged claims

Approve or reject claims (a note is mandatory)

View the audit log of any claim

Cannot approve own claims

# APPLICATION MODULES


| **Module** | **Description** |
| --- | --- |
| User & Grade Management | Employee profiles and grades (Junior / Senior / Manager) |
| Claim Management | Submit and track expense claims |
| Receipt Parsing (OCR + AI) | Read receipts from text, photo, or PDF and turn them into structured data |
| Policy Engine | Run all policy and fraud rules on a claim |
| Risk Scoring | Calculate a 0–100 risk score from triggered rules |
| Approval Workflow | Control claim status changes with guards |
| AI Audit Summary | Write a short explanation for flagged claims |
| Audit Log | Record every status change, who did it, and why |
| Policy Configuration | Store spending limits in the database |
| Reports (CLI) | Show flagged claims and history in tables |
# APPLICATION FLOW
## Application Start Flow
User opens the web app

System prompts:

a. Login as Employee

b. Login as Manager / Auditor

c. Exit

User is identified (by employee email from the seeded data)

User sees the menu for their role

Exit closes the app cleanly
## Claim Submission Flow
Employee pastes the receipt text

AI reads it and extracts:

a. Merchant

b. Date

c. Amount

d. Category

If AI fails or is offline, the regex fallback parser takes over

System validates the parsed data

Claim is saved with status `SUBMITTED`

Policy Engine runs all rules

Risk score is calculated

Claim moves to `AUTO_APPROVED` (score 0) or `FLAGGED_FOR_AUDIT` (score > 0)

For flagged claims, AI writes a 2-sentence summary

Flags, score, summary, and status are saved and shown on screen
## Review Flow
Manager opens the list of flagged claims

Picks a claim and reads the flags and AI summary

Approves or rejects with a mandatory note

System checks the guards (not own claim, not already decided)

Status updates and an audit log entry is written
## Audit Trail Flow
User asks for a claim's history

System shows every status change with actor, note, and time

# MAIN FEATURES
## 1. AI-Powered Receipt Parsing
Paste a messy receipt and get clean data back:

Merchant, date, amount, currency, category

Validated with Pydantic before use

Falls back to a regex parser if AI is unavailable
## 2. Role-Based Policy Limits
Limits depend on employee grade and expense category

Stored in the database, not hardcoded

Weekend spending allowed or not per role
## 3. Fraud & Anomaly Detection Rules
Category cap exceeded

Duplicate claims

Split transactions at the same merchant

Weekend spending

Restricted items (alcohol, tobacco, gift cards)
## 4. Risk Scoring
Each rule adds points

Total score is capped at 100

Score decides auto-approval or audit
## 5. Guarded Approval Workflow
Fixed status flow, no illegal jumps

Rejected claims are final

No self-approval

Notes required on every decision
## 6. Immutable Audit Trail
Every transition is logged

Log entries can only be added, never edited or deleted
## 7. AI Audit Summary
Short, plain-English reason for each flagged claim

Built only from facts the rules already proved
## 8. Offline-Safe Design
App keeps working with no internet or API quota

AI can be switched on or off using a config setting
## 9. Receipt Image / PDF Upload (OCR)
Upload a photo or PDF of a receipt instead of pasting text

OCR reads the image/PDF and extracts the raw text

The extracted text flows into the same `IReceiptParser` pipeline as pasted text

File path and a SHA-256 hash of the receipt are stored, so the same image uploaded twice is caught as a duplicate

# FUNCTIONAL REQUIREMENTS
## Module 1 — User & Grade Management
**Features**

Load employees from seed data

Identify user by email

Employee grade: JUNIOR / SENIOR / MANAGER

**API**

`POST /api/auth/login` `{ "email": "e102@company.com" }`
## Module 2 — Claim Management
**Features**

Submit a claim from receipt text

View own claims

View claim details (flags, score, summary)

**Claim Categories**

MEAL

TRAVEL

LODGING

SOFTWARE

OTHER

**Claim Statuses**

SUBMITTED

AUTO_APPROVED

FLAGGED_FOR_AUDIT

MANAGER_APPROVED

REJECTED

**API**

`POST /api/claims` `{ "employee_id": 102, "raw_text": "UBER TRIP #9921 - 2026-12-05 - Total INR 1,850.00" }` `GET /api/claims?employee_id=102`
## Module 3 — Receipt Parsing (AI + OCR)
**Features**

Extract structured data from messy text

Validate output with Pydantic

Regex fallback when AI fails

Upload a receipt photo or PDF instead of pasting text

OCR reads the file and hands the raw text to the same parser

Store the file path and a SHA-256 hash for duplicate-image detection

**API**

`POST /api/claims (multipart/form-data)` `fields: employee_id=102, receipt_file=receipt.jpg`

**Expected Design**

`IOcrReader` `  ├── TesseractOcrReader   (offline) ` `  └── GeminiVisionOcrReader (optional) `  `Flow: file -> IOcrReader -> raw text -> IReceiptParser -> rest of the pipeline`

**Example**

Input:

`UBER TRIP #9921 - 2026-12-05 Sat 11:30 PM - Airport Drop - Total INR 1,850.00`

Output:

`{` `  "merchant": "Uber",` `  "expense_date": "2026-12-05",` `  "amount": 1850.0,` `  "currency": "INR",` `  "category": "TRAVEL",` `  "detected_risk_hints": []` `}`
## Module 4 — Policy Engine & Risk Scoring
**Features**

Run all registered rules on a claim

Collect triggered flags with severity

Calculate risk score (0–100)

Add a new rule without changing existing ones

**Severity Levels**

LOW

MEDIUM

HIGH
## Module 5 — Approval Workflow
**Features**

Validate every status change

Manager approves or rejects flagged claims

Mandatory note on each decision

**Allowed Transitions**

`SUBMITTED -> AUTO_APPROVED` `SUBMITTED -> FLAGGED_FOR_AUDIT` `FLAGGED_FOR_AUDIT -> MANAGER_APPROVED` `FLAGGED_FOR_AUDIT -> REJECTED`

**API**

`GET /api/claims?status=FLAGGED_FOR_AUDIT` `PATCH /api/claims/15/review` `{ "manager_id": 201, "decision": "REJECT", "note": "Split bill to dodge cap" }`
## Module 6 — Audit Log
**Features**

Log every status change

Store who did it, the note, and the time

View full history of a claim

**API**

`GET /api/claims/15/audit-log`
## Module 7 — Policy Configuration
**Features**

Limits per grade and category

Weekend allowed flag per grade

Seeded on setup, editable in the DB

# COMPLEXITY LEVEL 1
## Analytics Dashboard & Export Reports
**Objective**

Give finance and leadership visibility into spending trends and exportable audit evidence, not just a per-claim view.

**Why**

Leadership wants trends, not a list of individual claims. Exports are also needed for external audits and for loading data into accounting tools.

**Features**

Spend by department, category, and month

Top flagged employees and most triggered rules

Approval turnaround time

Export reports to CSV, Excel, and PDF

**Effort:** Medium (2–3 days)
## Expected Design
`ReportService -> SQL aggregate (GROUP BY) queries over expense_claims and audit_flags`

**API**

`GET /api/reports/monthly-spend` `GET /api/reports/top-flags`

**Export**

`pandas.to_csv` / `to_excel` for CSV and Excel

`reportlab` for PDF

Optional later: a dedicated analytics dashboard page in the React frontend, backed by these report endpoints.

# COMPLEXITY LEVEL 2
## AI Assistant & Smart Insights
**Objective**

Use AI to make claims easier to submit and review, without letting it make the final call.
## AI FEATURES
### 1. AI Receipt Extraction
Turns messy receipt text into structured JSON.
### 2. AI Audit Brief
Writes a short summary for flagged claims.

Example:

> "Flagged as HIGH RISK (Score: 75/100). Employee submitted two separate meal claims at Taj Cafe on Dec 5 totalling ₹9,600, getting around the ₹5,000 Junior meal cap."

Only runs when the risk score is above 0.
## AI INTEGRATION
**Supported Providers**

Google Gemini (free tier, default)

Groq (free tier)

Ollama (local, offline)

OpenAI (optional, paid)

**Fallback**

Regex parser for receipts

Template-based summary

Controlled by `AI_MODE` in `.env` (`gemini` / `groq` / `ollama` / `offline`)
## Expected Design
`IReceiptParser` `  ├── LLMReceiptParser ` `  └── RegexFallbackParser `  `IAuditSummarizer` `  ├── LLMAuditSummarizer ` `  └── TemplateSummarizer `

# DESIGN EXPECTATION
Business services should depend only on abstractions.

Example:

`ExpenseAuditService` `      -> IReceiptParser` `      -> IAuditSummarizer` `      -> PolicyEngine` `      -> Repositories`

**Layers**

`React Frontend (UI)` `   ↓` `FastAPI Backend (ExpenseAuditService)` `   ↓` `Policy Engine / AI Adapters / State Machine` `   ↓` `Repositories (SQLAlchemy)` `   ↓` `PostgreSQL`

**Patterns Used**

Strategy / Rule pipeline (policy rules)

State machine (claim workflow)

Adapter + Fallback (AI providers)

Repository (database access)

Dependency Injection

# DATABASE TABLES


| **Table** | **Purpose** |
| --- | --- |
| employees | Profiles and grades |
| policy_limits | Limits per grade and category |
| expense_claims | Claims, status, risk score, AI summary |
| audit_flags | Rules triggered per claim |
| claim_audit_log | Status change history |
# SOLUTION REQUIREMENTS
The solution must include:

Python 3.11+ with a clean project structure

Relational SQL database: PostgreSQL

Proper layered architecture

SOLID principles implementation

Clean Code practices

Unit tests (pytest) for rules and state transitions

Rule engine implementation

Approval state machine with audit log

AI integration with offline fallback

FastAPI backend (with Swagger docs) and a basic React frontend UI

README with architecture diagram, setup, and demo steps

Git-based development workflow
