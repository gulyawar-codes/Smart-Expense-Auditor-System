from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.domain.enums import CATEGORY_SQL_LIST


class ReceiptUpload(Base):
    __tablename__ = "receipt_uploads"
    __table_args__ = (
        CheckConstraint(
            "parse_status IN ('PARSED', 'FAILED')",
            name="ck_receipt_uploads_parse_status",
        ),
        CheckConstraint(
            "source IN ('FILE', 'TEXT')",
            name="ck_receipt_uploads_source",
        ),
        CheckConstraint(
            f"parsed_category IS NULL OR parsed_category IN ({CATEGORY_SQL_LIST})",
            name="ck_receipt_uploads_parsed_category",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("employees.id"),
        nullable=False,
    )
    source: Mapped[str] = mapped_column(String(10), nullable=False)
    receipt_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    receipt_hash: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    parse_status: Mapped[str] = mapped_column(String(10), nullable=False)
    parsed_merchant: Mapped[str | None] = mapped_column(String(160), nullable=True)
    parsed_expense_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    parsed_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    parsed_category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    consumed_claim_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
