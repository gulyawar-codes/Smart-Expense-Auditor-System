from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.domain.enums import CATEGORY_VALUES
from app.domain.parsed_receipt import MERCHANT_MAX_LENGTH

AMOUNT_QUANTUM = Decimal("0.01")


class ReceiptParseJson(BaseModel):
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


class ExtractedReceiptFields(BaseModel):
    merchant: str
    expense_date: date
    amount: Decimal
    currency: str
    category: str

    @field_serializer("amount")
    def serialize_amount(self, value: Decimal) -> str:
        return f"{value:.2f}"


class ReceiptParseResponse(BaseModel):
    receipt_id: int
    parse_status: str
    warning: str | None = None
    extracted: ExtractedReceiptFields | None = None
    raw_text: str = ""


class ClaimCreateHybrid(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "example": {
                "employee_id": 102,
                "receipt_id": 41,
                "merchant": "Uber",
                "expense_date": "2026-12-05",
                "amount": "1850.00",
                "category": "CAB_FUEL",
                "no_of_people": 1,
                "description": "Airport drop",
            }
        },
    )

    employee_id: int
    receipt_id: int
    merchant: str
    expense_date: date
    amount: Decimal
    category: str
    no_of_people: int = 1
    description: str | None = None

    @field_validator("merchant")
    @classmethod
    def validate_merchant(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("merchant is required")
        if len(cleaned) > MERCHANT_MAX_LENGTH:
            raise ValueError(f"merchant must be at most {MERCHANT_MAX_LENGTH} characters")
        return cleaned

    @field_validator("amount", mode="before")
    @classmethod
    def coerce_amount(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.replace(",", "").strip()
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("amount must be a decimal number") from exc
        return amount.quantize(AMOUNT_QUANTUM, rounding=ROUND_HALF_UP)

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("amount must be greater than 0")
        return value

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        if value not in CATEGORY_VALUES:
            raise ValueError("category is invalid")
        return value

    @field_validator("no_of_people")
    @classmethod
    def validate_people(cls, value: int) -> int:
        if value < 1:
            raise ValueError("no_of_people must be at least 1")
        return value

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 500:
            raise ValueError("description must be at most 500 characters")
        return cleaned


class ReviewRequest(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "example": {
                "manager_id": 201,
                "decision": "REJECT",
                "note": "Split bill to dodge cap",
            }
        },
    )

    manager_id: int
    decision: Literal["APPROVE", "REJECT"]
    note: str = Field(..., max_length=1000)

    @field_validator("note")
    @classmethod
    def note_must_not_be_blank(cls, value: str) -> str:
        trimmed = (value or "").strip()
        if not trimmed:
            raise ValueError("note is required")
        if len(trimmed) > 1000:
            raise ValueError("note must be at most 1000 characters")
        return trimmed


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
                "category": "CAB_FUEL",
                "no_of_people": 1,
                "description": None,
                "status": "AUTO_APPROVED",
                "risk_score": 0,
                "ai_summary": None,
                "receipt_path": None,
                "receipt_hash": None,
                "parse_status": "PARSED",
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
    no_of_people: int = 1
    description: str | None = None
    status: str
    risk_score: int
    ai_summary: str | None = None
    receipt_id: int | None = None
    receipt_path: str | None = None
    receipt_hash: str | None = None
    parse_status: str = "PARSED"
    parsed_merchant: str | None = None
    parsed_expense_date: date | None = None
    parsed_amount: Decimal | None = None
    parsed_category: str | None = None
    flags: list[ClaimFlagResponse] = Field(default_factory=list)
    created_at: datetime

    @field_serializer("amount", "parsed_amount")
    def serialize_amount(self, value: Decimal | None) -> str | None:
        if value is None:
            return None
        return f"{value:.2f}"

    @field_validator("currency")
    @classmethod
    def strip_currency(cls, value: str) -> str:
        return value.strip()


class ClaimDetailResponse(ClaimResponse):
    raw_text: str


class AuditLogEntryResponse(BaseModel):
    id: int
    claim_id: int
    from_status: str | None = None
    to_status: str
    actor_id: int
    actor_name: str
    note: str | None = None
    timestamp: datetime
