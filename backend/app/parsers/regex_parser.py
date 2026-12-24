import re
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from app.domain.enums import Category
from app.domain.parsed_receipt import MERCHANT_MAX_LENGTH, ParsedReceipt
from app.parsers.base import IReceiptParser, ReceiptParseError

ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
DMY_DASH_DATE_RE = re.compile(r"\b(\d{2})-(\d{2})-(\d{4})\b")
DMY_SLASH_DATE_RE = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")

AMOUNT_NUMBER = r"-?(?:\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
TOTAL_AMOUNT_RE = re.compile(
    rf"(?:total|amount)\s*[:\-]?\s*(?:inr|rs\.?|₹|usd|\$)?\s*({AMOUNT_NUMBER})",
    re.IGNORECASE,
)
CURRENCY_AMOUNT_RE = re.compile(
    rf"(?:inr|rs\.?|₹|usd|\$)\s*({AMOUNT_NUMBER})",
    re.IGNORECASE,
)
MONEY_LOOKING_RE = re.compile(
    r"-?(?:\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+\.\d{2})"
)

USD_RE = re.compile(r"\bUSD\b", re.IGNORECASE)
INR_MARKER_RE = re.compile(r"(?:\bINR\b|\bRs\.?\b|₹)", re.IGNORECASE)

TRAILING_NOISE_TOKENS = {
    "trip",
    "subscription",
    "invoice",
    "receipt",
    "order",
    "check-in",
    "checkin",
}

CATEGORY_KEYWORDS: tuple[tuple[Category, tuple[str, ...]], ...] = (
    (Category.TRAVEL, ("uber", "ola", "taxi", "cab")),
    (Category.MEAL, ("cafe", "restaurant", "meal", "dinner", "lunch")),
    (Category.LODGING, ("hotel", "lodging", "stay")),
    (Category.SOFTWARE, ("github", "software", "subscription")),
)

RESTRICTED_HINTS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("alcohol", re.compile(r"\balcohol\b", re.IGNORECASE)),
    ("beer", re.compile(r"\bbeer\b", re.IGNORECASE)),
    ("wine", re.compile(r"\bwine\b", re.IGNORECASE)),
    ("whisky", re.compile(r"\bwhisky\b", re.IGNORECASE)),
    ("whiskey", re.compile(r"\bwhiskey\b", re.IGNORECASE)),
    ("tobacco", re.compile(r"\btobacco\b", re.IGNORECASE)),
    ("cigarette", re.compile(r"\bcigarette\b", re.IGNORECASE)),
    ("cigarettes", re.compile(r"\bcigarettes\b", re.IGNORECASE)),
    ("gift card", re.compile(r"\bgift\s+card\b", re.IGNORECASE)),
    ("giftcard", re.compile(r"\bgiftcard\b", re.IGNORECASE)),
)


class RegexFallbackParser(IReceiptParser):
    """Offline receipt parser. Dates in DD-MM-YYYY and DD/MM/YYYY are treated as DMY."""

    def parse(self, raw_text: str) -> ParsedReceipt:
        if raw_text is None or not str(raw_text).strip():
            raise ReceiptParseError("Receipt text is empty")

        text = str(raw_text).strip()
        expense_date, date_span = self._extract_date(text)
        merchant = self._extract_merchant(text, date_span)
        amount = self._extract_amount(text)
        currency = self._extract_currency(text)
        category = self._detect_category(text)
        hints = self._detect_risk_hints(text)

        try:
            return ParsedReceipt(
                merchant=merchant,
                expense_date=expense_date,
                amount=amount,
                currency=currency,
                category=category,
                detected_risk_hints=hints,
            )
        except ValidationError:
            raise

    def _extract_date(self, text: str) -> tuple[str, re.Match[str]]:
        iso_match = ISO_DATE_RE.search(text)
        if iso_match:
            return iso_match.group(1), iso_match

        dash_match = DMY_DASH_DATE_RE.search(text)
        if dash_match:
            day, month, year = dash_match.groups()
            return f"{year}-{month}-{day}", dash_match

        slash_match = DMY_SLASH_DATE_RE.search(text)
        if slash_match:
            day, month, year = slash_match.groups()
            return f"{year}-{month}-{day}", slash_match

        raise ReceiptParseError("Expense date not found")

    def _extract_merchant(self, text: str, date_span: re.Match[str]) -> str:
        prefix = text[: date_span.start()].strip(" \t-–—:")
        if " - " in prefix:
            prefix = prefix.split(" - ", 1)[0].strip()

        tokens = prefix.split()
        while tokens and re.fullmatch(r"#?[A-Za-z]*\d[A-Za-z0-9]*", tokens[-1]):
            tokens.pop()
        while tokens and tokens[-1].lower().strip("-:") in TRAILING_NOISE_TOKENS:
            tokens.pop()

        merchant = " ".join(tokens).strip(" -:")
        if not merchant:
            raise ReceiptParseError("Merchant not found")
        if len(merchant) > MERCHANT_MAX_LENGTH:
            raise ReceiptParseError(
                f"Merchant exceeds {MERCHANT_MAX_LENGTH} characters"
            )
        return merchant.title()

    def _extract_amount(self, text: str) -> Decimal:
        candidates = TOTAL_AMOUNT_RE.findall(text)
        if not candidates:
            candidates = CURRENCY_AMOUNT_RE.findall(text)
        if not candidates:
            candidates = MONEY_LOOKING_RE.findall(text)
        if not candidates:
            raise ReceiptParseError("Amount not found")

        raw_amount = candidates[-1].replace(",", "")
        try:
            return Decimal(raw_amount)
        except InvalidOperation as exc:
            raise ReceiptParseError("Amount not found") from exc

    def _extract_currency(self, text: str) -> str:
        if USD_RE.search(text) or "$" in text:
            return "USD"
        if INR_MARKER_RE.search(text):
            return "INR"
        return "INR"

    def _detect_category(self, text: str) -> Category:
        for category, keywords in CATEGORY_KEYWORDS:
            for keyword in keywords:
                if re.search(rf"\b{re.escape(keyword)}\b", text, re.IGNORECASE):
                    return category
        return Category.OTHER

    def _detect_risk_hints(self, text: str) -> list[str]:
        hints: list[str] = []
        for label, pattern in RESTRICTED_HINTS:
            if pattern.search(text):
                hints.append(label)
        return hints
