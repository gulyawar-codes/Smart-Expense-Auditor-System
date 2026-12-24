from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class ClaimCreateJson(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "example": {
                "employee_id": 102,
                "raw_text": "UBER TRIP #9921 - 2026-12-05 - Total INR 1,850.00",
            }
        },
    )

    employee_id: int
    raw_text: str

    @field_validator("raw_text")
    @classmethod
    def raw_text_must_not_be_blank(cls, value: str) -> str:
        if value is None or not str(value).strip():
            raise ValueError("raw_text is required")
        return value


class ClaimFlagResponse(BaseModel):
    rule_code: str
    severity: str
    message: str


class ClaimResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 15,
                "employee_id": 102,
                "merchant": "Uber",
                "expense_date": "2026-12-05",
                "amount": "1850.00",
                "currency": "INR",
                "category": "TRAVEL",
                "status": "SUBMITTED",
                "risk_score": 0,
                "ai_summary": None,
                "receipt_path": None,
                "receipt_hash": None,
                "flags": [],
                "created_at": "2026-12-05T10:00:00+05:30",
            }
        }
    )

    id: int
    employee_id: int
    merchant: str
    expense_date: date
    amount: Decimal
    currency: str
    category: str
    status: str
    risk_score: int
    ai_summary: str | None = None
    receipt_path: str | None = None
    receipt_hash: str | None = None
    flags: list[ClaimFlagResponse] = Field(default_factory=list)
    created_at: datetime

    @field_serializer("amount")
    def serialize_amount(self, value: Decimal) -> str:
        return f"{value:.2f}"

    @field_validator("currency")
    @classmethod
    def strip_currency(cls, value: str) -> str:
        return value.strip()
