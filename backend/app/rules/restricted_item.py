import re

from app.domain.enums import Severity
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext

RESTRICTED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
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


class RestrictedItemRule(BasePolicyRule):
    code = "RESTRICTED_ITEM"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        haystack = f"{context.raw_text or ''} {context.merchant or ''}"
        for label, pattern in RESTRICTED_PATTERNS:
            if pattern.search(haystack):
                return violation(
                    self.code,
                    Severity.MEDIUM,
                    f"Restricted item detected: {label}",
                )
        return None
