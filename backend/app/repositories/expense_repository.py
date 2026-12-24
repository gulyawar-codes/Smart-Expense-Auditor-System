from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.expense_claim import ExpenseClaim
from app.rules.context import merchant_match_key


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

    def list_filtered(
        self,
        employee_id: int | None = None,
        status: str | None = None,
    ) -> list[ExpenseClaim]:
        stmt = select(ExpenseClaim)
        if employee_id is not None:
            stmt = stmt.where(ExpenseClaim.employee_id == employee_id)
        if status is not None:
            stmt = stmt.where(ExpenseClaim.status == status)
        stmt = stmt.order_by(ExpenseClaim.created_at.desc(), ExpenseClaim.id.desc())
        return list(self.session.scalars(stmt).all())

    def find_duplicates(
        self,
        employee_id: int,
        merchant_key: str,
        expense_date: date,
        amount: Decimal,
        receipt_hash: str | None,
        exclude_claim_id: int | None,
    ) -> list[ExpenseClaim]:
        matches: list[ExpenseClaim] = []
        for claim in self.list_by_employee(employee_id):
            if claim.status == "REJECTED":
                continue
            if exclude_claim_id is not None and claim.id == exclude_claim_id:
                continue
            same_identity = (
                merchant_match_key(claim.merchant) == merchant_key
                and claim.expense_date == expense_date
                and Decimal(str(claim.amount)) == Decimal(str(amount))
            )
            same_hash = bool(receipt_hash) and claim.receipt_hash == receipt_hash
            if same_identity or same_hash:
                matches.append(claim)
        return matches

    def list_same_day_merchant_claims(
        self,
        employee_id: int,
        merchant_key: str,
        expense_date: date,
    ) -> list[ExpenseClaim]:
        return [
            claim
            for claim in self.list_by_employee(employee_id)
            if claim.status != "REJECTED"
            and merchant_match_key(claim.merchant) == merchant_key
            and claim.expense_date == expense_date
        ]
