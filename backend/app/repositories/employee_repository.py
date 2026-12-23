from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.employee import Employee


class EmployeeRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, employee_id: int) -> Employee | None:
        return self.session.get(Employee, employee_id)

    def get_by_email(self, email: str) -> Employee | None:
        normalized = email.strip().lower()
        if not normalized:
            return None
        stmt = select(Employee).where(func.lower(Employee.email) == normalized)
        return self.session.scalars(stmt).first()

    def list_all(self) -> list[Employee]:
        stmt = select(Employee).order_by(Employee.id)
        return list(self.session.scalars(stmt).all())
