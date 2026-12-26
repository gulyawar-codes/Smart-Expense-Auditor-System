from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.domain.enums import Category
from app.domain.parsed_receipt import ParsedReceipt
from app.parsers.base import ReceiptParseError
from app.parsers.regex_parser import RegexFallbackParser

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "receipts"
PARSER_SOURCE_FILES = (
    Path(__file__).resolve().parents[1] / "app" / "parsers" / "base.py",
    Path(__file__).resolve().parents[1] / "app" / "parsers" / "regex_parser.py",
    Path(__file__).resolve().parents[1] / "app" / "domain" / "parsed_receipt.py",
    Path(__file__).resolve().parents[1] / "app" / "domain" / "enums.py",
)

UBER_SAMPLE = (
    "UBER TRIP #9921 - 2026-12-05 Sat 11:30 PM - Airport Drop - Total INR 1,850.00"
)


def _read_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8").strip()


@pytest.fixture
def parser() -> RegexFallbackParser:
    return RegexFallbackParser()


def test_uber_sample_matches_spec_output(parser: RegexFallbackParser) -> None:
    parsed = parser.parse(UBER_SAMPLE)

    assert parsed.merchant == "Uber"
    assert parsed.expense_date == date(2026, 12, 5)
    assert parsed.amount == Decimal("1850.00")
    assert parsed.currency == "INR"
    assert parsed.category == Category.CAB_FUEL
    assert parsed.detected_risk_hints == []


@pytest.mark.parametrize(
    ("fixture_name", "merchant", "expense_date", "amount", "category"),
    [
        ("uber_travel.txt", "Uber", date(2026, 12, 5), Decimal("1850.00"), Category.CAB_FUEL),
        ("meal_taj.txt", "Taj Cafe", date(2026, 12, 5), Decimal("4800.00"), Category.FOOD),
        ("lodging_hotel.txt", "Hotel Taj", date(2026, 12, 4), Decimal("3500.00"), Category.BUSINESS),
        ("software_sub.txt", "Github", date(2026, 12, 1), Decimal("800.00"), Category.BUSINESS),
        ("other_misc.txt", "Office Mart", date(2026, 12, 3), Decimal("450.00"), Category.MISC),
    ],
)
def test_five_sample_receipts_parse_offline(
    parser: RegexFallbackParser,
    fixture_name: str,
    merchant: str,
    expense_date: date,
    amount: Decimal,
    category: Category,
) -> None:
    parsed = parser.parse(_read_fixture(fixture_name))

    assert parsed.merchant == merchant
    assert parsed.expense_date == expense_date
    assert parsed.amount == amount
    assert parsed.currency == "INR"
    assert parsed.category == category


def test_empty_text_raises_parse_error(parser: RegexFallbackParser) -> None:
    with pytest.raises(ReceiptParseError):
        parser.parse("   ")


def test_missing_amount_fails(parser: RegexFallbackParser) -> None:
    with pytest.raises(ReceiptParseError):
        parser.parse("UBER TRIP #9921 - 2026-12-05 - Airport Drop")


def test_usd_currency_fails_validation(parser: RegexFallbackParser) -> None:
    with pytest.raises(ValidationError):
        parser.parse("UBER TRIP #9921 - 2026-12-05 - Total USD 1,850.00")


def test_alphanumeric_trip_id_is_stripped_from_merchant(
    parser: RegexFallbackParser,
) -> None:
    parsed = parser.parse("UBER TRIP #E03UI - 2026-12-04 - Total INR 1,200.00")

    assert parsed.merchant == "Uber"


def test_comma_amount_becomes_two_place_decimal(parser: RegexFallbackParser) -> None:
    parsed = parser.parse("UBER TRIP #9921 - 2026-12-05 - Total INR 1,850.00")

    assert parsed.amount == Decimal("1850.00")


def test_hand_built_invalid_receipt_fails_pydantic() -> None:
    with pytest.raises(ValidationError):
        ParsedReceipt.model_validate(
            {
                "merchant": "Uber",
                "expense_date": "2026-12-05",
                "amount": -1,
                "currency": "INR",
                "category": "MEAL",
            }
        )


def test_omitted_risk_hints_default_to_empty_list() -> None:
    parsed = ParsedReceipt.model_validate(
        {
            "merchant": "Uber",
            "expense_date": "2026-12-05",
            "amount": 1850.0,
            "currency": "INR",
            "category": "CAB_FUEL",
        }
    )

    assert parsed.amount == Decimal("1850.00")
    assert parsed.detected_risk_hints == []


def test_dmy_date_normalizes_to_iso(parser: RegexFallbackParser) -> None:
    parsed = parser.parse("UBER TRIP - 05-12-2026 - Total INR 1850.00")

    assert parsed.expense_date == date(2026, 12, 5)


COPPER_SPOON_BILL = """The Copper Spoon (Demo)
7 Sample Road, Jaipur 302000
Restaurant Bill - Dinner
Date: 12-Dec-2026 (Saturday)
Red wine (bottle) 1 2,200.00
Subtotal 5,240.00
TOTAL PAID INR 5,502.00
"""


def test_month_name_dash_date_normalizes_to_iso(parser: RegexFallbackParser) -> None:
    parsed = parser.parse("UBER TRIP - 12-Dec-2026 - Total INR 1850.00")

    assert parsed.merchant == "Uber"
    assert parsed.expense_date == date(2026, 12, 12)


def test_month_name_space_date_normalizes_to_iso(parser: RegexFallbackParser) -> None:
    parsed = parser.parse("UBER TRIP - 12 Dec 2026 - Total INR 1850.00")

    assert parsed.merchant == "Uber"
    assert parsed.expense_date == date(2026, 12, 12)


def test_multiline_bill_uses_first_line_merchant_and_total_paid(
    parser: RegexFallbackParser,
) -> None:
    parsed = parser.parse(COPPER_SPOON_BILL)

    assert parsed.merchant == "The Copper Spoon (Demo)"
    assert parsed.expense_date == date(2026, 12, 12)
    assert parsed.amount == Decimal("5502.00")
    assert parsed.currency == "INR"
    assert parsed.category == Category.FOOD
    assert parsed.detected_risk_hints == ["wine"]


def test_missing_date_raises_expense_date_not_found(parser: RegexFallbackParser) -> None:
    with pytest.raises(ReceiptParseError, match="Expense date not found"):
        parser.parse("The Copper Spoon (Demo) - Total INR 5,502.00")


def test_parser_modules_have_no_fastapi_or_sql_imports() -> None:
    forbidden = ("fastapi", "sqlalchemy", "app.db", "app.models")
    for source_file in PARSER_SOURCE_FILES:
        contents = source_file.read_text(encoding="utf-8").lower()
        for token in forbidden:
            assert token not in contents
