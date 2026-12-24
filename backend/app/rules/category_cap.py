from app.domain.enums import Severity
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext


class CategoryCapRule(BasePolicyRule):
    code = "CATEGORY_CAP"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.get_limit is None:
            return None

        limit = context.get_limit(context.grade, context.category)
        if limit is None:
            return violation(
                self.code,
                Severity.HIGH,
                f"No policy limit configured for {context.grade} {context.category}",
            )

        if context.amount > limit.max_amount:
            return violation(
                self.code,
                Severity.MEDIUM,
                (
                    f"Claim amount {context.amount:.2f} exceeds {context.grade} "
                    f"{context.category} cap of {limit.max_amount:.2f}"
                ),
            )
        return None
