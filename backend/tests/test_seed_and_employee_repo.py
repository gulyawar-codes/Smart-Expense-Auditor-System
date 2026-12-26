from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.policy_repository import PolicyRepository
from scripts.seed import seed_database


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


def test_audit_log_repository_is_insert_only() -> None:
    assert not hasattr(AuditLogRepository, "update")
    assert not hasattr(AuditLogRepository, "delete")


def test_seed_is_idempotent_and_employee_repo_lookup() -> None:
    if not _postgres_is_reachable():
        pytest.skip("PostgreSQL is not reachable")

    first_counts = seed_database()
    second_counts = seed_database()

    assert first_counts == (7, 18)
    assert second_counts == (7, 18)

    session = SessionLocal()
    try:
        employee_repo = EmployeeRepository(session)
        policy_repo = PolicyRepository(session)

        lower = employee_repo.get_by_email("e102@company.com")
        upper = employee_repo.get_by_email("E102@company.com")
        padded = employee_repo.get_by_email("  E102@Company.com  ")
        missing = employee_repo.get_by_email("nobody@company.com")
        blank = employee_repo.get_by_email("")

        assert lower is not None
        assert lower.id == 102
        assert lower.name == "Rahul Mehta"
        assert upper is not None and upper.id == lower.id
        assert padded is not None and padded.id == lower.id
        assert missing is None
        assert blank is None

        junior_meal = policy_repo.get_limit("JUNIOR", "FOOD")
        assert junior_meal is not None
        assert junior_meal.max_amount == Decimal("5000.00")
        assert junior_meal.allow_weekend is False
        assert policy_repo.get_limit("JUNIOR", "UNKNOWN") is None
    finally:
        session.close()
