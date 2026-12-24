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
from tests.claim_dates import unique_weekday, unique_weekend


def _weekday_travel() -> str:
    return f"UBER TRIP #3301 - {unique_weekday()} - Total INR 1,050.00"


def _saturday_meal_a() -> str:
    return f"TAJ CAFE - {unique_weekend()} - Dinner - Total INR 1,100.00"


def _saturday_meal_b() -> str:
    return f"TAJ CAFE - {unique_weekend()} - Dinner - Total INR 1,150.00"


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


def _submit(client: TestClient, employee_id: int, raw_text: str) -> dict:
    response = client.post(
        "/api/claims",
        json={"employee_id": employee_id, "raw_text": raw_text},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_flagged_queue_returns_flagged_claims_and_hides_approved(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        first = _submit(client, 102, _saturday_meal_a())
        second = _submit(client, 102, _saturday_meal_b())
        approved = _submit(client, 102, _weekday_travel())
        created_ids.extend([first["id"], second["id"], approved["id"]])
        assert first["status"] == "FLAGGED_FOR_AUDIT"
        assert second["status"] == "FLAGGED_FOR_AUDIT"
        assert approved["status"] == "AUTO_APPROVED"

        response = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 201},
        )
        assert response.status_code == 200
        rows = response.json()
        ids = [row["id"] for row in rows]
        assert first["id"] in ids
        assert second["id"] in ids
        assert approved["id"] not in ids
        assert all(row["status"] == "FLAGGED_FOR_AUDIT" for row in rows)
        flagged_ids = [row["id"] for row in rows if row["id"] in {first["id"], second["id"]}]
        assert flagged_ids == [second["id"], first["id"]]
    finally:
        _delete_claims(created_ids)


def test_empty_flagged_queue_returns_empty_list(client: TestClient) -> None:
    _require_postgres()
    session = SessionLocal()
    try:
        flagged_count = (
            session.query(ExpenseClaim)
            .filter(ExpenseClaim.status == "FLAGGED_FOR_AUDIT")
            .count()
        )
    finally:
        session.close()
    if flagged_count:
        pytest.skip("Flagged claims already exist in the shared database")

    response = client.get(
        "/api/claims",
        params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 201},
    )
    assert response.status_code == 200
    assert response.json() == []


def test_employee_cannot_open_flagged_queue(client: TestClient) -> None:
    _require_postgres()
    response = client.get(
        "/api/claims",
        params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 102},
    )
    assert response.status_code == 403


def test_employee_can_read_own_detail_with_flags(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        meal_text = _saturday_meal_a()
        claim = _submit(client, 102, meal_text)
        created_ids.append(claim["id"])

        response = client.get(f"/api/claims/{claim['id']}", params={"viewer_id": 102})
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == claim["id"]
        assert body["raw_text"] == meal_text
        assert body["flags"]
        assert body["ai_summary"]
        assert body["risk_score"] > 0
    finally:
        _delete_claims(created_ids)


def test_employee_cannot_read_another_employees_claim(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal_a())
        created_ids.append(claim["id"])

        response = client.get(f"/api/claims/{claim['id']}", params={"viewer_id": 101})
        assert response.status_code == 403
    finally:
        _delete_claims(created_ids)


def test_manager_can_read_any_claim(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _weekday_travel())
        created_ids.append(claim["id"])

        response = client.get(f"/api/claims/{claim['id']}", params={"viewer_id": 201})
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == claim["id"]
        assert body["flags"] == []
        assert body["ai_summary"] is None
    finally:
        _delete_claims(created_ids)


def test_audit_log_order_matches_insert_order(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal_a())
        created_ids.append(claim["id"])
        review = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 201,
                "decision": "REJECT",
                "note": "Split bill to dodge cap",
            },
        )
        assert review.status_code == 200

        response = client.get(
            f"/api/claims/{claim['id']}/audit-log",
            params={"viewer_id": 201},
        )
        assert response.status_code == 200
        rows = response.json()
        assert [row["to_status"] for row in rows] == [
            "SUBMITTED",
            "FLAGGED_FOR_AUDIT",
            "REJECTED",
        ]
        assert rows[0]["actor_name"] == "System Actor"
        assert rows[-1]["actor_id"] == 201
        assert rows[-1]["actor_name"] == "Meera Kapoor"
        assert rows[-1]["note"] == "Split bill to dodge cap"
        assert rows[-1]["from_status"] == "FLAGGED_FOR_AUDIT"
        timestamps = [row["timestamp"] for row in rows]
        assert timestamps == sorted(timestamps)
    finally:
        _delete_claims(created_ids)


def test_employee_cannot_read_another_employees_audit_log(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal_a())
        created_ids.append(claim["id"])

        response = client.get(
            f"/api/claims/{claim['id']}/audit-log",
            params={"viewer_id": 101},
        )
        assert response.status_code == 403
    finally:
        _delete_claims(created_ids)


def test_unknown_claim_audit_log_returns_404(client: TestClient) -> None:
    _require_postgres()
    response = client.get("/api/claims/999999/audit-log", params={"viewer_id": 201})
    assert response.status_code == 404


def test_rejected_claim_leaves_flagged_queue(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        claim = _submit(client, 102, _saturday_meal_a())
        created_ids.append(claim["id"])

        before = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 201},
        )
        assert claim["id"] in {row["id"] for row in before.json()}

        review = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 201,
                "decision": "REJECT",
                "note": "Split bill to dodge cap",
            },
        )
        assert review.status_code == 200

        after = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 201},
        )
        assert after.status_code == 200
        assert claim["id"] not in {row["id"] for row in after.json()}
    finally:
        _delete_claims(created_ids)


def test_missing_viewer_id_returns_422(client: TestClient) -> None:
    response = client.get("/api/claims", params={"employee_id": 102})
    assert response.status_code == 422


def test_lowercase_status_returns_422(client: TestClient) -> None:
    _require_postgres()
    response = client.get(
        "/api/claims",
        params={"status": "flagged_for_audit", "viewer_id": 201},
    )
    assert response.status_code == 422


def test_audit_log_path_is_not_captured_as_claim_id(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    assert "/api/claims/{claim_id}/audit-log" in spec["paths"]
    assert "/api/claims/{claim_id}" in spec["paths"]
