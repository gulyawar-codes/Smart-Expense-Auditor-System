from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.employee_repository import EmployeeRepository
from app.services.auth_service import AuthService


def get_employee_repository(db: Session = Depends(get_db)) -> EmployeeRepository:
    return EmployeeRepository(db)


def get_auth_service(
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
) -> AuthService:
    return AuthService(employee_repo)


__all__ = ["get_db", "get_employee_repository", "get_auth_service"]
