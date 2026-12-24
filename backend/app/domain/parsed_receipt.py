from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import Category

MERCHANT_MAX_LENGTH = 160
AMOUNT_QUANTUM = Decimal("0.01")


class ParsedReceipt(BaseModel):
    model_config = ConfigDict(extra="ignore")

    merchant: str
    expense_date: date
    amount: Decimal
    currency: str
    category: Category
    detected_risk_hints: list[str] = Field(default_factory=list)

    @field_validator("merchant", mode="before")
    @classmethod
    def strip_merchant(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("merchant")
    @classmethod
    def validate_merchant(cls, value: str) -> str:
        if not value:
            raise ValueError("merchant must be non-empty")
        if len(value) > MERCHANT_MAX_LENGTH:
            raise ValueError(
                f"merchant must be at most {MERCHANT_MAX_LENGTH} characters"
            )
        return value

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

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        if value != "INR":
            raise ValueError("currency must be INR")
        return value

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value
