from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.policy_limit import PolicyLimit


class PolicyRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_limit(self, grade: str, category: str) -> PolicyLimit | None:
        stmt = select(PolicyLimit).where(
            PolicyLimit.grade == grade,
            PolicyLimit.category == category,
        )
        return self.session.scalars(stmt).first()

    def list_all(self) -> list[PolicyLimit]:
        stmt = select(PolicyLimit).order_by(PolicyLimit.grade, PolicyLimit.category)
        return list(self.session.scalars(stmt).all())
