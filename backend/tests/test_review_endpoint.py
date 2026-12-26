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
from app.parsers.regex_parser import RegexFallbackParser
from app.repositories.audit_flag_repository import AuditFlagRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.receipt_repository import ReceiptRepository
from app.rules.engine import build_default_engine
from app.schemas.claims import ReviewRequest
from app.scoring.risk_scorer import RiskScorer
from app.services.expense_audit_service import ExpenseAuditService
from app.summarizers.template_summarizer import TemplateSummarizer
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday, unique_weekend


def _weekday_travel() -> str:
    return f"UBER TRIP #1200 - {unique_weekday()} - Total INR 1,200.00"


def _saturday_meal() -> str:
    return f"TAJ CAFE - {unique_weekend()} - Dinner - Total INR 1,200.00"


def _manager_restricted_meal() -> str:
    return f"TAJ CAFE - {unique_weekday()} - Dinner beer - Total INR 1,200.00"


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


def _claim_status(claim_id: int) -> str:
    session = SessionLocal()
    try:
        claim = session.get(ExpenseClaim, claim_id)
        assert claim is not None
        return claim.status
    finally:
        session.close()


def _submit(client: TestClient, employee_id: int, raw_text: str) -> dict:
    from tests.claim_submit import submit_claim

    return submit_claim(client, employee_id, raw_text)


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_approve_with_note_updates_status_and_writes_audit_row(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])
        assert claim["status"] == "FLAGGED_FOR_AUDIT"

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 201,
                "decision": "APPROVE",
                "note": "  Within policy after review  ",
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "MANAGER_APPROVED"
        assert body["flags"]
        assert body["ai_summary"]

        logs = _audit_rows(claim["id"])
        assert len(logs) == 3
        review_row = logs[-1]
        assert review_row.from_status == "FLAGGED_FOR_AUDIT"
        assert review_row.to_status == "MANAGER_APPROVED"
        assert review_row.actor_id == 201
        assert review_row.note == "Within policy after review"
        assert review_row.timestamp is not None
    finally:
        _delete_claims(created_ids)


def test_reject_with_note_updates_status(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 201,
                "decision": "REJECT",
                "note": "Split bill to dodge cap",
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "REJECTED"
    finally:
        _delete_claims(created_ids)


def test_missing_note_returns_422(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={"manager_id": 201, "decision": "REJECT"},
        )
        assert response.status_code == 422
        assert _claim_status(claim["id"]) == "FLAGGED_FOR_AUDIT"
        assert len(_audit_rows(claim["id"])) == 2
    finally:
        _delete_claims(created_ids)


def test_blank_note_returns_422(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={"manager_id": 201, "decision": "REJECT", "note": "   "},
        )
        assert response.status_code == 422
        assert _claim_status(claim["id"]) == "FLAGGED_FOR_AUDIT"
        assert len(_audit_rows(claim["id"])) == 2
    finally:
        _delete_claims(created_ids)


def test_employee_actor_returns_403(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 102,
                "decision": "APPROVE",
                "note": "Looks fine",
            },
        )
        assert response.status_code == 403
        assert _claim_status(claim["id"]) == "FLAGGED_FOR_AUDIT"
    finally:
        _delete_claims(created_ids)


def test_system_actor_review_returns_403(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])
        assert claim["status"] == "FLAGGED_FOR_AUDIT"

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 1,
                "decision": "REJECT",
                "note": "System actor cannot review",
            },
        )
        assert response.status_code == 403
        assert _claim_status(claim["id"]) == "FLAGGED_FOR_AUDIT"
        assert len(_audit_rows(claim["id"])) == 2
    finally:
        _delete_claims(created_ids)


def test_manager_reviewing_own_claim_returns_403(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 201, _manager_restricted_meal())
        created_ids.append(claim["id"])
        assert claim["status"] == "FLAGGED_FOR_AUDIT"

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 201,
                "decision": "APPROVE",
                "note": "Approving my own meal",
            },
        )
        assert response.status_code == 403
        assert _claim_status(claim["id"]) == "FLAGGED_FOR_AUDIT"
    finally:
        _delete_claims(created_ids)


def test_second_decision_returns_409(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])

        first = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 201,
                "decision": "REJECT",
                "note": "Split bill to dodge cap",
            },
        )
        assert first.status_code == 200

        second = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 201,
                "decision": "APPROVE",
                "note": "Changed my mind",
            },
        )
        assert second.status_code == 409
        assert _claim_status(claim["id"]) == "REJECTED"
        assert len(_audit_rows(claim["id"])) == 3
    finally:
        _delete_claims(created_ids)


def test_unknown_claim_returns_404(client: TestClient) -> None:
    _require_postgres()
    response = client.patch(
        "/api/claims/999999/review",
        json={
            "manager_id": 201,
            "decision": "REJECT",
            "note": "Split bill to dodge cap",
        },
    )
    assert response.status_code == 404


def test_unknown_manager_returns_404(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 9999,
                "decision": "REJECT",
                "note": "Split bill to dodge cap",
            },
        )
        assert response.status_code == 404
        assert _claim_status(claim["id"]) == "FLAGGED_FOR_AUDIT"
    finally:
        _delete_claims(created_ids)


def test_auto_approved_claim_review_returns_409(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _weekday_travel())
        created_ids.append(claim["id"])
        assert claim["status"] == "AUTO_APPROVED"

        response = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 201,
                "decision": "REJECT",
                "note": "Should not be reviewable",
            },
        )
        assert response.status_code == 409
        assert _claim_status(claim["id"]) == "AUTO_APPROVED"
    finally:
        _delete_claims(created_ids)


def test_audit_insert_failure_rolls_back_status(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    session = SessionLocal()

    class _FailingAuditLogRepository(AuditLogRepository):
        def add(self, entry: ClaimAuditLog) -> ClaimAuditLog:
            raise SQLAlchemyError("audit insert failed")

    try:
        claim = _submit(client, 102, _saturday_meal())
        created_ids.append(claim["id"])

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
            audit_flag_repo=AuditFlagRepository(session),
            audit_log_repo=_FailingAuditLogRepository(session),
            receipt_repo=ReceiptRepository(session),
        )
        with pytest.raises(Exception):
            service.review_claim(
                claim["id"],
                ReviewRequest(
                    manager_id=201,
                    decision="REJECT",
                    note="Split bill to dodge cap",
                ),
            )
        session.rollback()
        assert _claim_status(claim["id"]) == "FLAGGED_FOR_AUDIT"
        assert len(_audit_rows(claim["id"])) == 2
    finally:
        session.close()
        _delete_claims(created_ids)


def test_review_openapi_documents_contract(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    patch_op = spec["paths"]["/api/claims/{claim_id}/review"]["patch"]
    assert "403" in patch_op["responses"]
    assert "409" in patch_op["responses"]
    assert "422" in patch_op["responses"]
