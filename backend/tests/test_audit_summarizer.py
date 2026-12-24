from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import get_audit_summarizer
from app.core.config import Settings, get_settings
from app.db.session import SessionLocal
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.expense_claim import ExpenseClaim
from app.summarizers.factory import build_audit_summarizer
from app.summarizers.fallback_summarizer import FallbackAuditSummarizer
from app.summarizers.llm_summarizer import LLMAuditSummarizer
from app.summarizers.template_summarizer import TemplateSummarizer
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday, unique_weekend


def _weekday_travel() -> str:
    return f"UBER TRIP #1200 - {unique_weekday()} - Total INR 1,200.00"


def _saturday_meal() -> str:
    return f"TAJ CAFE - {unique_weekend()} - Dinner - Total INR 1,200.00"


def _taj_meal() -> str:
    return f"TAJ CAFE - {unique_weekday()} - Dinner - Total INR 4,800.00"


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


class _CountingSummarizer:
    def __init__(self) -> None:
        self.calls = 0

    def summarize(self, claim, flags, score) -> str:
        self.calls += 1
        return "should not be used"


class _FailingSummarizer:
    def summarize(self, claim, flags, score) -> str:
        raise RuntimeError("llm down")


class _FixedSummarizer:
    def summarize(self, claim, flags, score) -> str:
        return "LLM summary from fake model."


def test_template_contains_score_and_flag_message() -> None:
    claim = SimpleNamespace(merchant="Taj Cafe", expense_date="2026-12-05", amount="4800.00")
    flags = [
        SimpleNamespace(
            severity="HIGH",
            message="Split transactions at Taj Cafe on 2026-12-05 sum to 9600.00 which exceeds cap 5000.00",
        )
    ]
    summary = TemplateSummarizer().summarize(claim, flags, 50)
    assert "50/100" in summary
    assert "Taj Cafe" in summary
    assert "5000" in summary


def test_offline_factory_never_constructs_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_args, **_kwargs):
        raise AssertionError("LLM summarizer should not be constructed in offline mode")

    monkeypatch.setattr("app.summarizers.factory.LLMAuditSummarizer", _boom)
    summarizer = build_audit_summarizer(Settings(ai_mode="offline", gemini_api_key="secret"))
    assert isinstance(summarizer, TemplateSummarizer)


def test_score_zero_does_not_call_summarizer() -> None:
    _require_postgres()
    app = create_app()
    counter = _CountingSummarizer()
    app.dependency_overrides[get_audit_summarizer] = lambda: counter
    client = TestClient(app)
    created_ids: list[int] = []
    try:
        response = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _weekday_travel()},
        )
        created_ids.append(response.json()["id"])
        assert response.json()["ai_summary"] is None
        assert counter.calls == 0
    finally:
        app.dependency_overrides.clear()
        _delete_claims(created_ids)


def test_flagged_offline_stores_template_summary() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        response = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _saturday_meal()},
        )
        body = response.json()
        created_ids.append(body["id"])
        assert body["status"] == "FLAGGED_FOR_AUDIT"
        assert body["ai_summary"]
        assert "10/100" in body["ai_summary"]
        assert body["flags"][0]["message"] in body["ai_summary"]
    finally:
        _delete_claims(created_ids)


def test_fake_llm_failure_stores_template_and_keeps_flag() -> None:
    _require_postgres()
    app = create_app()
    app.dependency_overrides[get_audit_summarizer] = lambda: FallbackAuditSummarizer(
        primary=_FailingSummarizer(),
        fallback=TemplateSummarizer(),
    )
    client = TestClient(app)
    created_ids: list[int] = []
    try:
        response = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _saturday_meal()},
        )
        body = response.json()
        created_ids.append(body["id"])
        assert response.status_code == 201
        assert body["status"] == "FLAGGED_FOR_AUDIT"
        assert "10/100" in body["ai_summary"]
    finally:
        app.dependency_overrides.clear()
        _delete_claims(created_ids)


def test_fake_llm_text_is_stored() -> None:
    _require_postgres()
    app = create_app()
    app.dependency_overrides[get_audit_summarizer] = lambda: FallbackAuditSummarizer(
        primary=_FixedSummarizer(),
        fallback=TemplateSummarizer(),
    )
    client = TestClient(app)
    created_ids: list[int] = []
    try:
        response = client.post(
            "/api/claims",
            json={"employee_id": 102, "raw_text": _saturday_meal()},
        )
        body = response.json()
        created_ids.append(body["id"])
        assert body["ai_summary"] == "LLM summary from fake model."
    finally:
        app.dependency_overrides.clear()
        _delete_claims(created_ids)


def test_split_demo_template_includes_merchant_and_cap() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        meal_text = _taj_meal()
        first = client.post("/api/claims", json={"employee_id": 102, "raw_text": meal_text})
        second = client.post("/api/claims", json={"employee_id": 102, "raw_text": meal_text})
        created_ids.extend([first.json()["id"], second.json()["id"]])
        summary = second.json()["ai_summary"]
        assert "Taj Cafe" in summary
        assert "5000" in summary
    finally:
        _delete_claims(created_ids)


def test_llm_summarizer_uses_injected_complete() -> None:
    summarizer = LLMAuditSummarizer(
        api_key="test",
        complete=lambda _prompt: "Flagged claim. Restated rule facts only.",
    )
    claim = SimpleNamespace(
        merchant="Uber",
        expense_date="2026-12-05",
        amount="1850.00",
        category="TRAVEL",
    )
    text_value = summarizer.summarize(claim, [], 10)
    assert text_value == "Flagged claim. Restated rule facts only."
