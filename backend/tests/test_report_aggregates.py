from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.expense_claim import ExpenseClaim
from scripts.seed import seed_database

FLAGGED_AT = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
DECIDED_AT = FLAGGED_AT + timedelta(hours=1.25)


def _postgres_is_reachable() -> bool:
    settings = get_settings()
    probe_engine = create_engine(
        settings.database_url,
        connect_args={"connect_timeout": 2},
    )
    try:
        with probe_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
    finally:
        probe_engine.dispose()


def _require_postgres() -> None:
    if not _postgres_is_reachable():
        pytest.skip("PostgreSQL is not reachable")
    seed_database()


def _snapshot_claim_data() -> dict[str, list[dict]]:
    session = SessionLocal()
    try:
        claims = [
            {
                "id": row.id,
                "employee_id": row.employee_id,
                "merchant": row.merchant,
                "expense_date": row.expense_date,
                "amount": row.amount,
                "currency": row.currency,
                "category": row.category,
                "raw_text": row.raw_text,
                "receipt_path": row.receipt_path,
                "receipt_hash": row.receipt_hash,
                "status": row.status,
                "risk_score": row.risk_score,
                "ai_summary": row.ai_summary,
                "created_at": row.created_at,
            }
            for row in session.query(ExpenseClaim).order_by(ExpenseClaim.id).all()
        ]
        flags = [
            {
                "id": row.id,
                "claim_id": row.claim_id,
                "rule_code": row.rule_code,
                "severity": row.severity,
                "message": row.message,
                "created_at": row.created_at,
            }
            for row in session.query(AuditFlag).order_by(AuditFlag.id).all()
        ]
        logs = [
            {
                "id": row.id,
                "claim_id": row.claim_id,
                "from_status": row.from_status,
                "to_status": row.to_status,
                "actor_id": row.actor_id,
                "note": row.note,
                "timestamp": row.timestamp,
            }
            for row in session.query(ClaimAuditLog).order_by(ClaimAuditLog.id).all()
        ]
        return {"claims": claims, "flags": flags, "logs": logs}
    finally:
        session.close()


def _clear_claim_data() -> None:
    session = SessionLocal()
    try:
        session.query(AuditFlag).delete(synchronize_session=False)
        session.query(ClaimAuditLog).delete(synchronize_session=False)
        session.query(ExpenseClaim).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()


def _restore_claim_data(snapshot: dict[str, list[dict]]) -> None:
    session = SessionLocal()
    try:
        for row in snapshot["claims"]:
            session.add(ExpenseClaim(**row))
        session.flush()
        for row in snapshot["flags"]:
            session.add(AuditFlag(**row))
        for row in snapshot["logs"]:
            session.add(ClaimAuditLog(**row))
        session.flush()
        session.execute(
            text(
                "SELECT setval(pg_get_serial_sequence('expense_claims', 'id'), "
                "COALESCE((SELECT MAX(id) FROM expense_claims), 1), true)"
            )
        )
        session.execute(
            text(
                "SELECT setval(pg_get_serial_sequence('audit_flags', 'id'), "
                "COALESCE((SELECT MAX(id) FROM audit_flags), 1), true)"
            )
        )
        session.execute(
            text(
                "SELECT setval(pg_get_serial_sequence('claim_audit_log', 'id'), "
                "COALESCE((SELECT MAX(id) FROM claim_audit_log), 1), true)"
            )
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _add_claim(
    session,
    *,
    employee_id: int,
    merchant: str,
    expense_date: date,
    amount: str,
    category: str,
    status: str,
    risk_score: int,
    flags: list[tuple[str, str, str]] | None = None,
    flagged_at: datetime | None = None,
    decided_status: str | None = None,
    decided_at: datetime | None = None,
) -> ExpenseClaim:
    claim = ExpenseClaim(
        employee_id=employee_id,
        merchant=merchant,
        expense_date=expense_date,
        amount=Decimal(amount),
        currency="INR",
        category=category,
        raw_text=f"{merchant} {expense_date.isoformat()} {amount}",
        status=status,
        risk_score=risk_score,
    )
    session.add(claim)
    session.flush()
    session.add(
        ClaimAuditLog(
            claim_id=claim.id,
            from_status=None,
            to_status="SUBMITTED",
            actor_id=1,
            note="Claim submitted",
            timestamp=flagged_at or datetime(2026, 12, 5, 8, 0, tzinfo=timezone.utc),
        )
    )
    auto_status = "FLAGGED_FOR_AUDIT" if risk_score > 0 else "AUTO_APPROVED"
    session.add(
        ClaimAuditLog(
            claim_id=claim.id,
            from_status="SUBMITTED",
            to_status=auto_status,
            actor_id=1,
            note="Automatic audit decision",
            timestamp=flagged_at or datetime(2026, 12, 5, 8, 1, tzinfo=timezone.utc),
        )
    )
    if decided_status is not None:
        session.add(
            ClaimAuditLog(
                claim_id=claim.id,
                from_status="FLAGGED_FOR_AUDIT",
                to_status=decided_status,
                actor_id=201,
                note="Manager decision",
                timestamp=decided_at or DECIDED_AT,
            )
        )
    for rule_code, severity, message in flags or []:
        session.add(
            AuditFlag(
                claim_id=claim.id,
                rule_code=rule_code,
                severity=severity,
                message=message,
            )
        )
    return claim


def _insert_report_fixture() -> None:
    session = SessionLocal()
    try:
        _add_claim(
            session,
            employee_id=102,
            merchant="Uber",
            expense_date=date(2026, 12, 5),
            amount="1200.00",
            category="CAB_FUEL",
            status="AUTO_APPROVED",
            risk_score=0,
        )
        _add_claim(
            session,
            employee_id=102,
            merchant="Taj Cafe",
            expense_date=date(2026, 12, 8),
            amount="4800.00",
            category="FOOD",
            status="AUTO_APPROVED",
            risk_score=0,
        )
        _add_claim(
            session,
            employee_id=102,
            merchant="Taj Cafe",
            expense_date=date(2026, 12, 8),
            amount="4800.00",
            category="FOOD",
            status="REJECTED",
            risk_score=40,
            flags=[("SPLIT_TRANSACTION", "HIGH", "Split bill over meal cap")],
            flagged_at=FLAGGED_AT,
            decided_status="REJECTED",
            decided_at=DECIDED_AT,
        )
        _add_claim(
            session,
            employee_id=102,
            merchant="City Lodge",
            expense_date=date(2026, 12, 12),
            amount="1500.00",
            category="BUSINESS",
            status="FLAGGED_FOR_AUDIT",
            risk_score=30,
            flags=[("CATEGORY_CAP", "MEDIUM", "Lodging over cap")],
            flagged_at=datetime(2026, 12, 12, 11, 0, tzinfo=timezone.utc),
        )
        _add_claim(
            session,
            employee_id=104,
            merchant="Misc Store",
            expense_date=date(2026, 12, 9),
            amount="999.00",
            category="MISC",
            status="REJECTED",
            risk_score=20,
            flags=[("RESTRICTED_ITEM", "HIGH", "Restricted item")],
            flagged_at=datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc),
            decided_status="REJECTED",
            decided_at=datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc),
        )
        _add_claim(
            session,
            employee_id=1,
            merchant="System Vendor",
            expense_date=date(2026, 12, 9),
            amount="100.00",
            category="MISC",
            status="FLAGGED_FOR_AUDIT",
            risk_score=10,
            flags=[("WEEKEND_SPEND", "LOW", "Weekend spend")],
            flagged_at=datetime(2026, 12, 9, 13, 0, tzinfo=timezone.utc),
        )
        _add_claim(
            session,
            employee_id=103,
            merchant="Uber",
            expense_date=date(2026, 12, 6),
            amount="800.00",
            category="CAB_FUEL",
            status="MANAGER_APPROVED",
            risk_score=25,
            flags=[("CATEGORY_CAP", "MEDIUM", "Travel over cap")],
            flagged_at=datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc),
            decided_status="MANAGER_APPROVED",
            decided_at=datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc),
        )
        _add_claim(
            session,
            employee_id=102,
            merchant="Uber",
            expense_date=date(2026, 1, 15),
            amount="500.00",
            category="CAB_FUEL",
            status="AUTO_APPROVED",
            risk_score=0,
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@pytest.fixture(scope="module")
def isolated_claim_tables():
    _require_postgres()
    snapshot = _snapshot_claim_data()
    _clear_claim_data()
    try:
        yield
    finally:
        _clear_claim_data()
        _restore_claim_data(snapshot)


@pytest.fixture
def client(isolated_claim_tables) -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def report_fixture(isolated_claim_tables):
    _clear_claim_data()
    _insert_report_fixture()
    try:
        yield
    finally:
        _clear_claim_data()


def _spend_row(rows: list[dict], month: str, department: str, category: str) -> dict | None:
    for row in rows:
        if (
            row["month"] == month
            and row["department"] == department
            and row["category"] == category
        ):
            return row
    return None


def test_manager_gets_monthly_spend_grouped(client: TestClient, report_fixture) -> None:
    response = client.get("/api/reports/monthly-spend", params={"viewer_id": 201})
    assert response.status_code == 200
    rows = response.json()["rows"]
    travel = _spend_row(rows, "2026-12", "Sales", "CAB_FUEL")
    meal = _spend_row(rows, "2026-12", "Sales", "FOOD")
    engineering = _spend_row(rows, "2026-12", "Engineering", "CAB_FUEL")
    january = _spend_row(rows, "2026-01", "Sales", "CAB_FUEL")
    assert travel == {
        "month": "2026-12",
        "department": "Sales",
        "category": "CAB_FUEL",
        "total_amount": "1200.00",
        "claim_count": 1,
    }
    assert meal["total_amount"] == "4800.00"
    assert meal["claim_count"] == 1
    assert engineering["total_amount"] == "800.00"
    assert january["total_amount"] == "500.00"
    months_departments_categories = [
        (row["month"], row["department"], row["category"]) for row in rows
    ]
    assert months_departments_categories == sorted(months_departments_categories)


def test_rejected_and_pending_amounts_are_absent_from_spend(
    client: TestClient, report_fixture
) -> None:
    response = client.get("/api/reports/monthly-spend", params={"viewer_id": 201})
    assert response.status_code == 200
    rows = response.json()["rows"]
    amounts = {row["total_amount"] for row in rows}
    categories = {(row["department"], row["category"], row["total_amount"]) for row in rows}
    assert "999.00" not in amounts
    assert ("Sales", "BUSINESS", "1500.00") not in categories
    assert ("Sales", "FOOD", "9600.00") not in categories
    assert ("Finance", "MISC", "999.00") not in categories


def test_month_filter_keeps_only_requested_month(
    client: TestClient, report_fixture
) -> None:
    response = client.get(
        "/api/reports/monthly-spend",
        params={"viewer_id": 201, "month": "2026-12"},
    )
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert rows
    assert all(row["month"] == "2026-12" for row in rows)
    assert _spend_row(rows, "2026-01", "Sales", "CAB_FUEL") is None


def test_invalid_month_returns_422(client: TestClient, isolated_claim_tables) -> None:
    response = client.get(
        "/api/reports/monthly-spend",
        params={"viewer_id": 201, "month": "2026-13"},
    )
    assert response.status_code == 422


def test_top_flagged_employees_ranks_102_and_hides_system_actor(
    client: TestClient, report_fixture
) -> None:
    response = client.get("/api/reports/top-flags", params={"viewer_id": 201})
    assert response.status_code == 200
    payload = response.json()
    employees = payload["top_flagged_employees"]
    ids = [row["employee_id"] for row in employees]
    assert 1 not in ids
    assert ids[0] == 102
    rahul = employees[0]
    assert rahul["name"] == "Rahul Mehta"
    assert rahul["department"] == "Sales"
    assert rahul["flagged_claim_count"] == 2


def test_most_triggered_rules_includes_split_transaction(
    client: TestClient, report_fixture
) -> None:
    response = client.get("/api/reports/top-flags", params={"viewer_id": 201})
    assert response.status_code == 200
    rules = {
        row["rule_code"]: row["trigger_count"]
        for row in response.json()["most_triggered_rules"]
    }
    assert "SPLIT_TRANSACTION" in rules
    assert rules["SPLIT_TRANSACTION"] >= 1


def test_turnaround_is_number_and_pending_count_is_correct(
    client: TestClient, report_fixture
) -> None:
    response = client.get("/api/reports/top-flags", params={"viewer_id": 201})
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload["average_turnaround_hours"], (int, float))
    assert payload["average_turnaround_hours"] > 0
    assert payload["pending_review_count"] == 2
    assert payload["decided_review_count"] == 3


def test_employee_viewer_is_forbidden(client: TestClient, isolated_claim_tables) -> None:
    spend = client.get("/api/reports/monthly-spend", params={"viewer_id": 102})
    flags = client.get("/api/reports/top-flags", params={"viewer_id": 102})
    assert spend.status_code == 403
    assert flags.status_code == 403


def test_missing_viewer_id_returns_422(client: TestClient, isolated_claim_tables) -> None:
    spend = client.get("/api/reports/monthly-spend")
    flags = client.get("/api/reports/top-flags")
    assert spend.status_code == 422
    assert flags.status_code == 422


def test_unknown_viewer_returns_404(client: TestClient, isolated_claim_tables) -> None:
    response = client.get("/api/reports/monthly-spend", params={"viewer_id": 9999})
    assert response.status_code == 404


def test_empty_database_returns_empty_reports(
    client: TestClient, isolated_claim_tables
) -> None:
    _clear_claim_data()
    spend = client.get("/api/reports/monthly-spend", params={"viewer_id": 201})
    flags = client.get("/api/reports/top-flags", params={"viewer_id": 201})
    assert spend.status_code == 200
    assert spend.json() == {"rows": []}
    assert flags.status_code == 200
    payload = flags.json()
    assert payload["top_flagged_employees"] == []
    assert payload["most_triggered_rules"] == []
    assert payload["average_turnaround_hours"] is None
    assert payload["pending_review_count"] == 0
    assert payload["decided_review_count"] == 0
