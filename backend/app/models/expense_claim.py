from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.domain.enums import CATEGORY_SQL_LIST


class ExpenseClaim(Base):
    __tablename__ = "expense_claims"
    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="ck_expense_claims_amount_positive",
        ),
        CheckConstraint(
            "no_of_people >= 1",
            name="ck_expense_claims_no_of_people_positive",
        ),
        CheckConstraint(
            f"category IN ({CATEGORY_SQL_LIST})",
            name="ck_expense_claims_category",
        ),
        CheckConstraint(
            "status IN ('SUBMITTED', 'AUTO_APPROVED', 'FLAGGED_FOR_AUDIT', "
            "'MANAGER_APPROVED', 'REJECTED')",
            name="ck_expense_claims_status",
        ),
        CheckConstraint(
            "risk_score >= 0 AND risk_score <= 100",
            name="ck_expense_claims_risk_score_range",
        ),
        CheckConstraint(
            "parse_status IN ('PARSED', 'FAILED')",
            name="ck_expense_claims_parse_status",
        ),
        Index("ix_expense_claims_receipt_hash", "receipt_hash"),
        Index("ix_expense_claims_status", "status"),
        Index(
            "ix_expense_claims_employee_merchant_date",
            "employee_id",
            "merchant",
            "expense_date",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("employees.id"),
        nullable=False,
    )
    merchant: Mapped[str] = mapped_column(String(160), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        CHAR(3),
        nullable=False,
        default="INR",
        server_default="INR",
    )
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    no_of_people: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    receipt_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("receipt_uploads.id"),
        nullable=True,
    )
    receipt_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    receipt_hash: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    parse_status: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="PARSED",
        server_default="PARSED",
    )
    parsed_merchant: Mapped[str | None] = mapped_column(String(160), nullable=True)
    parsed_expense_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    parsed_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    parsed_category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    risk_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
