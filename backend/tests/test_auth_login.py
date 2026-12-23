from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.api.deps import get_auth_service
from app.core.config import get_settings
from app.main import create_app
from app.services.auth_service import AuthService, role_from_grade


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


class _FailingEmployeeRepository:
    def get_by_email(self, email: str) -> None:
        raise OperationalError("SELECT 1", {}, Exception("db down"))


class _InvalidGradeEmployeeRepository:
    def get_by_email(self, email: str) -> SimpleNamespace:
        return SimpleNamespace(
            id=999,
            name="Bad Grade",
            email=email.strip().lower(),
            grade="UNKNOWN",
            department="Test",
        )


def test_role_from_grade_mappings_and_invalid() -> None:
    assert role_from_grade("JUNIOR") == "EMPLOYEE"
    assert role_from_grade("SENIOR") == "EMPLOYEE"
    assert role_from_grade("MANAGER") == "MANAGER"
    with pytest.raises(HTTPException) as exc_info:
        role_from_grade("INTERN")
    assert exc_info.value.status_code == 500


def test_login_openapi_schema_documents_endpoint() -> None:
    client = TestClient(create_app())
    spec = client.get("/openapi.json").json()

    login_op = spec["paths"]["/api/auth/login"]["post"]
    assert "200" in login_op["responses"]
    assert "404" in login_op["responses"]
    assert "422" in login_op["responses"]
    assert "LoginRequest" in spec["components"]["schemas"]
    assert "LoginResponse" in spec["components"]["schemas"]


def test_login_junior_employee_returns_employee_role() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = client.post("/api/auth/login", json={"email": "e102@company.com"})

    assert response.status_code == 200
    assert response.json() == {
        "id": 102,
        "name": "Rahul Mehta",
        "email": "e102@company.com",
        "grade": "JUNIOR",
        "department": "Sales",
        "role": "EMPLOYEE",
    }


def test_login_senior_employee_returns_employee_role() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = client.post("/api/auth/login", json={"email": "e103@company.com"})

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 103
    assert body["email"] == "e103@company.com"
    assert body["grade"] == "SENIOR"
    assert body["role"] == "EMPLOYEE"


def test_login_manager_returns_manager_role() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = client.post("/api/auth/login", json={"email": "e201@company.com"})

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 201
    assert body["email"] == "e201@company.com"
    assert body["grade"] == "MANAGER"
    assert body["role"] == "MANAGER"


def test_login_system_account_returns_manager_role() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = client.post("/api/auth/login", json={"email": "system@company.com"})

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 1
    assert body["grade"] == "MANAGER"
    assert body["role"] == "MANAGER"


def test_login_mixed_case_and_whitespace_succeeds() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = client.post("/api/auth/login", json={"email": "  E102@Company.com  "})

    assert response.status_code == 200
    assert response.json()["id"] == 102
    assert response.json()["email"] == "e102@company.com"


def test_login_ignores_extra_fields() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = client.post(
        "/api/auth/login",
        json={"email": "e102@company.com", "extra_field": "ignored"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == 102


def test_login_unknown_email_returns_404() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = client.post("/api/auth/login", json={"email": "nobody@company.com"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Employee not found"}


def test_login_missing_email_returns_422() -> None:
    client = TestClient(create_app())

    response = client.post("/api/auth/login", json={})

    assert response.status_code == 422


@pytest.mark.parametrize("email", ["", "   ", "not-an-email", "e102"])
def test_login_blank_or_invalid_email_returns_422(email: str) -> None:
    client = TestClient(create_app())

    response = client.post("/api/auth/login", json={"email": email})

    assert response.status_code == 422


def test_login_overly_long_email_returns_422() -> None:
    client = TestClient(create_app())
    long_email = f"{'a' * 170}@company.com"
    assert len(long_email) > 180

    response = client.post("/api/auth/login", json={"email": long_email})

    assert response.status_code == 422


def test_login_get_method_not_allowed() -> None:
    client = TestClient(create_app())

    response = client.get("/api/auth/login")

    assert response.status_code == 405


def test_login_database_error_returns_500_not_404() -> None:
    app = create_app()
    app.dependency_overrides[get_auth_service] = lambda: AuthService(
        _FailingEmployeeRepository()  # type: ignore[arg-type]
    )
    client = TestClient(app)

    response = client.post("/api/auth/login", json={"email": "e102@company.com"})

    assert response.status_code == 500
    assert response.json() == {"detail": "Database error"}


def test_login_invalid_grade_configuration_returns_500() -> None:
    app = create_app()
    app.dependency_overrides[get_auth_service] = lambda: AuthService(
        _InvalidGradeEmployeeRepository()  # type: ignore[arg-type]
    )
    client = TestClient(app)

    response = client.post("/api/auth/login", json={"email": "bad@company.com"})

    assert response.status_code == 500
    assert response.json() == {"detail": "Invalid employee grade configuration"}
