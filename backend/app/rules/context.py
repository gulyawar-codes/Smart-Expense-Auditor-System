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
    get_limit: Callable[[str, str], Any] | None = None
    find_duplicates: Callable[..., list[Any]] | None = None
    list_same_day_merchant_claims: Callable[..., list[Any]] | None = None

    @property
    def merchant_key(self) -> str:
        return merchant_match_key(self.merchant)
