import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import get_expense_audit_service
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.expense_claim import ExpenseClaim
from app.repositories.audit_flag_repository import AuditFlagRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.parsers.regex_parser import RegexFallbackParser
from app.repositories.policy_repository import PolicyRepository
from app.rules.engine import build_default_engine
from app.scoring.risk_scorer import RiskScorer
from app.services.expense_audit_service import ExpenseAuditService
from app.summarizers.template_summarizer import TemplateSummarizer
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday, unique_weekend


def _weekday_travel() -> str:
    return f"UBER TRIP #1200 - {unique_weekday()} - Total INR 1,200.00"


def _saturday_meal() -> str:
    return f"TAJ CAFE - {unique_weekend()} - Dinner - Total INR 1,200.00"


def _taj_meal(expense_date: str) -> str:
    return f"TAJ CAFE - {expense_date} - Dinner - Total INR 4,800.00"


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


def _delete_claims(claim_ids: list[int]) -> None:
    if not claim_ids:
        return
    session = SessionLocal()
    try:
        session.query(AuditFlag).filter(AuditFlag.claim_id.in_(claim_ids)).delete(
            synchronize_session=False
        )
        session.query(ClaimAuditLog).filter(ClaimAuditLog.claim_id.in_(claim_ids)).delete(
            synchronize_session=False
        )
        session.query(ExpenseClaim).filter(ExpenseClaim.id.in_(claim_ids)).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


def _audit_rows(claim_id: int) -> list[ClaimAuditLog]:
    session = SessionLocal()
    try:
        return AuditLogRepository(session).list_by_claim(claim_id)
    finally:
        session.close()


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_weekday_junior_travel_auto_approves(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        response = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _weekday_travel()},
        )
        assert response.status_code == 201
        body = response.json()
        created_ids.append(body["id"])
        assert body["status"] == "AUTO_APPROVED"
        assert body["risk_score"] == 0
        assert body["flags"] == []
        assert body["ai_summary"] is None

        logs = _audit_rows(body["id"])
        assert [(row.from_status, row.to_status, row.actor_id) for row in logs] == [
            (None, "SUBMITTED", 1),
            ("SUBMITTED", "AUTO_APPROVED", 1),
        ]

        listed = client.get(
            "/api/claims",
            params={"employee_id": 102, "viewer_id": 102},
        ).json()
        listed_claim = next(row for row in listed if row["id"] == body["id"])
        assert listed_claim["status"] == "AUTO_APPROVED"
    finally:
        _delete_claims(created_ids)


def test_junior_saturday_meal_is_flagged_for_weekend(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        response = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _saturday_meal()},
        )
        assert response.status_code == 201
        body = response.json()
        created_ids.append(body["id"])
        assert body["status"] == "FLAGGED_FOR_AUDIT"
        assert body["risk_score"] == 10
        assert [flag["rule_code"] for flag in body["flags"]] == ["WEEKEND_SPEND"]
        assert body["ai_summary"]
    finally:
        _delete_claims(created_ids)


def test_second_taj_cafe_meal_triggers_split(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    meal_text = _taj_meal(unique_weekday())
    try:
        first = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": meal_text},
        )
        second = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": meal_text},
        )
        created_ids.extend([first.json()["id"], second.json()["id"]])
        assert first.status_code == 201
        assert second.status_code == 201
        body = second.json()
        assert body["status"] == "FLAGGED_FOR_AUDIT"
        assert body["risk_score"] >= 50
        assert "SPLIT_TRANSACTION" in [flag["rule_code"] for flag in body["flags"]]
        assert body["ai_summary"]
        assert "Taj Cafe" in body["ai_summary"]
    finally:
        _delete_claims(created_ids)


def test_identical_second_submit_is_duplicate(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    text_value = f"UBER TRIP #777 - {unique_weekday()} - Total INR 1,100.00"
    try:
        first = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": text_value},
        )
        second = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": text_value},
        )
        created_ids.extend([first.json()["id"], second.json()["id"]])
        assert first.json()["status"] == "AUTO_APPROVED"
        assert second.json()["status"] == "FLAGGED_FOR_AUDIT"
        assert second.json()["risk_score"] == 40
        assert "DUPLICATE_CLAIM" in [flag["rule_code"] for flag in second.json()["flags"]]
    finally:
        _delete_claims(created_ids)


def test_flag_persist_failure_rolls_back_claim() -> None:
    _require_postgres()
    session = SessionLocal()
    before = session.query(ExpenseClaim).count()

    class _FailingFlagRepository(AuditFlagRepository):
        def add(self, flag: AuditFlag) -> AuditFlag:
            raise SQLAlchemyError("flag insert failed")

    service = ExpenseAuditService(
        session=session,
        employee_repo=EmployeeRepository(session),
        expense_repo=ExpenseRepository(session),
        parser=RegexFallbackParser(),
        ocr_reader=type("Ocr", (), {"read": lambda self, path: ""})(),
        engine=build_default_engine(),
        scorer=RiskScorer(),
        summarizer=TemplateSummarizer(),
        policy_repo=PolicyRepository(session),
        audit_flag_repo=_FailingFlagRepository(session),
        audit_log_repo=AuditLogRepository(session),
    )
    try:
        with pytest.raises(Exception):
            service.submit_from_text(102, _saturday_meal())
        session.rollback()
        after = session.query(ExpenseClaim).count()
        assert after == before
    finally:
        session.close()
