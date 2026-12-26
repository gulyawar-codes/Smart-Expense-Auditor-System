from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any


def merchant_match_key(merchant: str) -> str:
    return " ".join((merchant or "").strip().lower().split())


@dataclass
class RuleContext:
    employee_id: int
    grade: str
    merchant: str
    expense_date: date
    amount: Decimal
    category: str
    raw_text: str
    receipt_hash: str | None = None
    claim_id: int | None = None
    no_of_people: int = 1
    parse_status: str | None = None
    parsed_merchant: str | None = None
    parsed_expense_date: date | None = None
    parsed_amount: Decimal | None = None
    parsed_category: str | None = None
    get_limit: Callable[[str, str], Any] | None = None
    find_duplicates: Callable[..., list[Any]] | None = None
    list_same_day_merchant_claims: Callable[..., list[Any]] | None = None

    @property
    def merchant_key(self) -> str:
        return merchant_match_key(self.merchant)
