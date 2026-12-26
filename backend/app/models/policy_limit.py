from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Identity,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.domain.enums import CATEGORY_SQL_LIST


class PolicyLimit(Base):
    __tablename__ = "policy_limits"
    __table_args__ = (
        CheckConstraint(
            "grade IN ('JUNIOR', 'SENIOR', 'MANAGER')",
            name="ck_policy_limits_grade",
        ),
        CheckConstraint(
            f"category IN ({CATEGORY_SQL_LIST})",
            name="ck_policy_limits_category",
        ),
        CheckConstraint(
            "max_amount >= 0",
            name="ck_policy_limits_max_amount_non_negative",
        ),
        UniqueConstraint(
            "grade",
            "category",
            name="uq_policy_limits_grade_category",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    grade: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    max_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    allow_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False)
