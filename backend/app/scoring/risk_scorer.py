import logging

from app.rules.base import RuleViolation

logger = logging.getLogger(__name__)

RULE_WEIGHTS = {
    "CATEGORY_CAP": 40,
    "DUPLICATE_CLAIM": 40,
    "SPLIT_TRANSACTION": 50,
    "WEEKEND_SPEND": 10,
    "RESTRICTED_ITEM": 25,
    "AMOUNT_MISMATCH": 40,
    "DATE_MISMATCH": 35,
    "MERCHANT_MISMATCH": 20,
    "CATEGORY_MISMATCH": 10,
    "RECEIPT_UNVERIFIED": 25,
}


class RiskScorer:
    def score(self, violations: list[RuleViolation]) -> int:
        total = 0
        for violation in violations:
            weight = RULE_WEIGHTS.get(violation.rule_code)
            if weight is None:
                logger.warning("Unknown rule code %s scored as 0", violation.rule_code)
                weight = 0
            total += weight
        return min(100, total)
