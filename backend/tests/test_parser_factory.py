from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.domain.enums import Category
from app.domain.parsed_receipt import ParsedReceipt
from app.parsers.base import IReceiptParser, ReceiptParseError
from app.parsers.factory import build_receipt_parser
from app.parsers.fallback_parser import FallbackReceiptParser
from app.parsers.llm_parser import LLMReceiptParser
from app.parsers.regex_parser import RegexFallbackParser

UBER_SAMPLE = (
    "UBER TRIP #9921 - 2026-12-05 Sat 11:30 PM - Airport Drop - Total INR 1,850.00"
)


def _uber_receipt() -> ParsedReceipt:
    return ParsedReceipt(
        merchant="Uber",
        expense_date=date(2026, 12, 5),
        amount=Decimal("1850.00"),
        currency="INR",
        category=Category.CAB_FUEL,
        detected_risk_hints=[],
    )


class FakePrimaryParser(IReceiptParser):
    def __init__(self, result: ParsedReceipt | None = None, error: Exception | None = None) -> None:
        self.result = result
        self.error = error
        self.calls = 0

    def parse(self, raw_text: str) -> ParsedReceipt:
        self.calls += 1
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


class CountingRegexParser(RegexFallbackParser):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def parse(self, raw_text: str) -> ParsedReceipt:
        self.calls += 1
        return super().parse(raw_text)


def test_primary_success_returns_llm_result_and_skips_regex() -> None:
    primary = FakePrimaryParser(result=_uber_receipt())
    regex = CountingRegexParser()
    parser = FallbackReceiptParser(primary=primary, fallback=regex)

    parsed = parser.parse(UBER_SAMPLE)

    assert parsed.merchant == "Uber"
    assert primary.calls == 1
    assert regex.calls == 0


def test_primary_exception_falls_back_to_regex() -> None:
    primary = FakePrimaryParser(error=RuntimeError("provider down"))
    parser = FallbackReceiptParser(primary=primary, fallback=RegexFallbackParser())

    parsed = parser.parse(UBER_SAMPLE)

    assert parsed.merchant == "Uber"
    assert parsed.amount == Decimal("1850.00")
    assert parsed.category == Category.CAB_FUEL


def test_primary_bad_json_falls_back_to_regex() -> None:
    llm = LLMReceiptParser(api_key="test-key", complete=lambda _prompt: "{bad json}")
    parser = FallbackReceiptParser(primary=llm, fallback=RegexFallbackParser())

    parsed = parser.parse(UBER_SAMPLE)

    assert parsed.merchant == "Uber"
    assert parsed.currency == "INR"


def test_primary_invalid_category_falls_back_to_regex() -> None:
    llm = LLMReceiptParser(
        api_key="test-key",
        complete=lambda _prompt: (
            '{"merchant":"Uber","expense_date":"2026-12-05","amount":"1850.00",'
            '"currency":"INR","category":"MEAL","detected_risk_hints":[]}'
        ),
    )
    parser = FallbackReceiptParser(primary=llm, fallback=RegexFallbackParser())

    parsed = parser.parse(UBER_SAMPLE)

    assert parsed.category == Category.CAB_FUEL


def test_offline_factory_never_constructs_llm_client(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_args, **_kwargs):
        raise AssertionError("LLM client should not be constructed in offline mode")

    monkeypatch.setattr("app.parsers.factory.LLMReceiptParser", _boom)
    settings = Settings(ai_mode="offline", gemini_api_key="secret-key")

    parser = build_receipt_parser(settings)

    assert isinstance(parser, RegexFallbackParser)


def test_gemini_without_key_uses_regex() -> None:
    settings = Settings(ai_mode="gemini", gemini_api_key="")

    parser = build_receipt_parser(settings)

    assert isinstance(parser, RegexFallbackParser)


def test_unknown_ai_mode_uses_regex() -> None:
    settings = Settings(ai_mode="foo", gemini_api_key="secret-key")

    parser = build_receipt_parser(settings)

    assert isinstance(parser, RegexFallbackParser)


def test_successful_llm_json_is_pydantic_validated() -> None:
    llm = LLMReceiptParser(
        api_key="test-key",
        complete=lambda _prompt: """```json
{"merchant":"Uber","expense_date":"2026-12-05","amount":"1850.00","currency":"Rs","category":"cab_fuel","detected_risk_hints":[],"extra":"ignore"}
```""",
    )

    parsed = llm.parse(UBER_SAMPLE)

    assert parsed.merchant == "Uber"
    assert parsed.amount == Decimal("1850.00")
    assert parsed.currency == "INR"
    assert parsed.category == Category.CAB_FUEL


def test_regex_failure_after_llm_failure_raises_parse_error() -> None:
    primary = FakePrimaryParser(error=RuntimeError("provider down"))
    parser = FallbackReceiptParser(primary=primary, fallback=RegexFallbackParser())

    with pytest.raises(ReceiptParseError, match="Expense date not found"):
        parser.parse("not a receipt")


def test_gemini_with_key_builds_fallback_parser() -> None:
    settings = Settings(ai_mode="gemini", gemini_api_key="secret-key")

    parser = build_receipt_parser(settings)

    assert isinstance(parser, FallbackReceiptParser)
    assert isinstance(parser.primary, LLMReceiptParser)
    assert isinstance(parser.fallback, RegexFallbackParser)


def test_llm_parser_rejects_invalid_amount() -> None:
    llm = LLMReceiptParser(
        api_key="test-key",
        complete=lambda _prompt: (
            '{"merchant":"Uber","expense_date":"2026-12-05","amount":-1,'
            '"currency":"INR","category":"CAB_FUEL"}'
        ),
    )

    with pytest.raises(ValidationError):
        llm.parse(UBER_SAMPLE)
