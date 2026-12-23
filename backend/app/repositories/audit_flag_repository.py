from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_flag import AuditFlag


class AuditFlagRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, flag: AuditFlag) -> AuditFlag:
        self.session.add(flag)
        self.session.flush()
        return flag

    def list_by_claim(self, claim_id: int) -> list[AuditFlag]:
        stmt = (
            select(AuditFlag)
            .where(AuditFlag.claim_id == claim_id)
            .order_by(AuditFlag.id)
        )
        return list(self.session.scalars(stmt).all())
