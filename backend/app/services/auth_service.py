from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import not_found_exception
from app.repositories.employee_repository import EmployeeRepository
from app.schemas.auth import LoginResponse


def role_from_grade(grade: str) -> str:
    if grade == "MANAGER":
        return "MANAGER"
    if grade in {"JUNIOR", "SENIOR"}:
        return "EMPLOYEE"
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Invalid employee grade configuration",
    )


class AuthService:
    def __init__(self, employee_repo: EmployeeRepository) -> None:
        self.employee_repo = employee_repo

    def login(self, email: str) -> LoginResponse:
        try:
            employee = self.employee_repo.get_by_email(email)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc

        if employee is None:
            raise not_found_exception("Employee not found")

        return LoginResponse(
            id=employee.id,
            name=employee.name,
            email=employee.email,
            grade=employee.grade,
            department=employee.department,
            role=role_from_grade(employee.grade),
        )
