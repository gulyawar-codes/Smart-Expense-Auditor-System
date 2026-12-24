from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.expense_claim import ExpenseClaim


class ExpenseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, claim: ExpenseClaim) -> ExpenseClaim:
        self.session.add(claim)
        self.session.flush()
        return claim

    def get_by_id(self, claim_id: int) -> ExpenseClaim | None:
        return self.session.get(ExpenseClaim, claim_id)

    def list_by_employee(self, employee_id: int) -> list[ExpenseClaim]:
        stmt = (
            select(ExpenseClaim)
            .where(ExpenseClaim.employee_id == employee_id)
            .order_by(ExpenseClaim.created_at.desc(), ExpenseClaim.id.desc())
        )
        return list(self.session.scalars(stmt).all())

    def list_by_status(self, status: str) -> list[ExpenseClaim]:
        stmt = (
            select(ExpenseClaim)
            .where(ExpenseClaim.status == status)
            .order_by(ExpenseClaim.id)
        )
        return list(self.session.scalars(stmt).all())
