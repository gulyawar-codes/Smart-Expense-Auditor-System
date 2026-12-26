from decimal import Decimal, ROUND_HALF_UP

from app.domain.enums import Severity
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext

AMOUNT_QUANTUM = Decimal("0.01")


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

        people = context.no_of_people if context.no_of_people and context.no_of_people > 0 else 1
        per_person = (context.amount / Decimal(people)).quantize(
            AMOUNT_QUANTUM,
            rounding=ROUND_HALF_UP,
        )
        if per_person > limit.max_amount:
            return violation(
                self.code,
                Severity.MEDIUM,
                (
                    f"Per-person amount {per_person:.2f} for {people} people exceeds "
                    f"{context.grade} {context.category} cap of {limit.max_amount:.2f}"
                ),
            )
        return None
