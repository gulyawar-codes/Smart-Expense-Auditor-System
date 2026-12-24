from app.domain.enums import Severity
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext

SATURDAY = 5
SUNDAY = 6


class WeekendSpendRule(BasePolicyRule):
    code = "WEEKEND_SPEND"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.expense_date.weekday() not in {SATURDAY, SUNDAY}:
            return None
        if context.get_limit is None:
            return None

        limit = context.get_limit(context.grade, context.category)
        if limit is None or limit.allow_weekend:
            return None

        return violation(
            self.code,
            Severity.LOW,
            (
                f"Weekend spend on {context.expense_date.isoformat()} is not allowed "
                f"for {context.grade} {context.category}"
            ),
        )
