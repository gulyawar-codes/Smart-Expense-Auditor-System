from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import get_ocr_reader
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.expense_claim import ExpenseClaim
from app.parsers.regex_parser import RegexFallbackParser
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "receipts"


def _uber_text(expense_date: str | None = None) -> str:
    day = expense_date or unique_weekday()
    return f"UBER TRIP #9921 - {day} - Total INR 1,850.00"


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


def _count_claims() -> int:
    session = SessionLocal()
    try:
        return session.query(ExpenseClaim).count()
    finally:
        session.close()


class _StubOcr:
    def __init__(self, text: str) -> None:
        self.text = text

    def read(self, file_path: str) -> str:
        return self.text


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_json_uber_sample_saves_submitted_claim(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        response = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _uber_text()},
        )
        assert response.status_code == 201
        body = response.json()
        created_ids.append(body["id"])
        assert body["status"] == "AUTO_APPROVED"
        assert body["merchant"] == "Uber"
        assert body["amount"] == "1850.00"
        assert body["currency"] == "INR"
        assert body["category"] == "TRAVEL"
        assert body["risk_score"] == 0
        assert body["flags"] == []
        assert body["ai_summary"] is None
        assert body["receipt_path"] is None
        assert body["receipt_hash"] is None
    finally:
        _delete_claims(created_ids)


def test_unknown_employee_returns_404(client: TestClient) -> None:
    _require_postgres()
    response = client.post(
        "/api/claims",
        json={"employee_id": 9999, "raw_text": _uber_text()},
    )
    assert response.status_code == 404


def test_blank_text_returns_422(client: TestClient) -> None:
    _require_postgres()
    response = client.post(
        "/api/claims",
        json={"employee_id": 102, "raw_text": "   "},
    )
    assert response.status_code == 422


def test_unparsable_text_returns_422_and_inserts_nothing(client: TestClient) -> None:
    _require_postgres()
    before = _count_claims()
    response = client.post(
        "/api/claims",
        json={"employee_id": 102, "raw_text": "this is not a receipt"},
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "Expense date not found"
    assert _count_claims() == before


def test_get_returns_only_requested_employee_claims(client: TestClient) -> None:
    _require_postgres()
    created_ids: list[int] = []
    try:
        first = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _uber_text()},
        )
        second = client.post(
            "/api/claims",
            json={
                "employee_id": 101,
                "raw_text": f"UBER TRIP #1001 - {unique_weekday()} - Total INR 900.00",
            },
        )
        created_ids.extend([first.json()["id"], second.json()["id"]])

        response = client.get("/api/claims", params={"employee_id": 102, "viewer_id": 102})
        assert response.status_code == 200
        rows = response.json()
        assert rows
        assert all(row["employee_id"] == 102 for row in rows)
        assert first.json()["id"] in {row["id"] for row in rows}
        assert second.json()["id"] not in {row["id"] for row in rows}
    finally:
        _delete_claims(created_ids)


def test_get_missing_employee_id_returns_422(client: TestClient) -> None:
    response = client.get("/api/claims")
    assert response.status_code == 422


def test_get_unknown_employee_returns_404(client: TestClient) -> None:
    _require_postgres()
    response = client.get("/api/claims", params={"employee_id": 9999, "viewer_id": 102})
    assert response.status_code == 404


def test_multipart_sample_saves_path_and_hash(client: TestClient) -> None:
    _require_postgres()
    app = client.app
    receipt_text = _uber_text()
    app.dependency_overrides[get_ocr_reader] = lambda: _StubOcr(receipt_text)
    created_ids: list[int] = []
    sample = FIXTURES_DIR / "receipt_sample.png"
    try:
        response = client.post(
            "/api/claims",
            data={"employee_id": "102"},
            files={"receipt_file": ("receipt_sample.png", sample.read_bytes(), "image/png")},
        )
        assert response.status_code == 201
        body = response.json()
        created_ids.append(body["id"])
        assert body["status"] == "AUTO_APPROVED"
        assert body["merchant"] == "Uber"
        assert body["receipt_path"]
        assert body["receipt_hash"]
        assert len(body["receipt_hash"]) == 64
        stored = Path(__file__).resolve().parents[1] / body["receipt_path"]
        assert stored.exists()
    finally:
        app.dependency_overrides.clear()
        _delete_claims(created_ids)
        uploads = Path(__file__).resolve().parents[1] / "uploads"
        for path in uploads.glob("*"):
            if path.name != ".gitkeep":
                path.unlink()


def test_json_and_file_together_returns_422(client: TestClient) -> None:
    _require_postgres()
    sample = FIXTURES_DIR / "receipt_sample.png"
    response = client.post(
        "/api/claims",
        data={"employee_id": "102", "raw_text": _uber_text()},
        files={"receipt_file": ("receipt_sample.png", sample.read_bytes(), "image/png")},
    )
    assert response.status_code == 422


def test_claims_openapi_documents_json_and_multipart(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    post_op = spec["paths"]["/api/claims"]["post"]
    content = post_op["requestBody"]["content"]
    assert "application/json" in content
    assert "multipart/form-data" in content


def test_post_claims_with_ai_mode_offline_saves_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.parsers.factory import build_receipt_parser

    _require_postgres()
    monkeypatch.setenv("AI_MODE", "offline")
    monkeypatch.setenv("GEMINI_API_KEY", "should-not-be-used")
    get_settings.cache_clear()
    created_ids: list[int] = []
    try:
        settings = get_settings()
        assert settings.ai_mode == "offline"
        parser = build_receipt_parser(settings)
        assert isinstance(parser, RegexFallbackParser)

        client = TestClient(create_app())
        response = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _uber_text()},
        )
        assert response.status_code == 201
        body = response.json()
        created_ids.append(body["id"])
        assert body["status"] == "AUTO_APPROVED"
        assert body["merchant"] == "Uber"
        assert body["amount"] == "1850.00"

        session = SessionLocal()
        try:
            stored = session.get(ExpenseClaim, body["id"])
            assert stored is not None
            assert stored.status == "AUTO_APPROVED"
            assert stored.merchant == "Uber"
        finally:
            session.close()
    finally:
        get_settings.cache_clear()
        _delete_claims(created_ids)
