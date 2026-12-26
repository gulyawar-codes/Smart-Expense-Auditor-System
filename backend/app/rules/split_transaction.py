from decimal import Decimal

from app.domain.enums import Severity
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext


class SplitTransactionRule(BasePolicyRule):
    code = "SPLIT_TRANSACTION"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.get_limit is None or context.list_same_day_merchant_claims is None:
            return None

        limit = context.get_limit(context.grade, context.category)
        if limit is None:
            return None

        claims = list(
            context.list_same_day_merchant_claims(
                employee_id=context.employee_id,
                merchant_key=context.merchant_key,
                expense_date=context.expense_date,
            )
        )
        current_included = any(
            context.claim_id is not None and getattr(claim, "id", None) == context.claim_id
            for claim in claims
        )
        total = sum((Decimal(str(claim.amount)) for claim in claims), Decimal("0.00"))
        count = len(claims)
        if not current_included:
            total += context.amount
            count += 1

        people = context.no_of_people if context.no_of_people and context.no_of_people > 0 else 1
        effective_cap = Decimal(str(limit.max_amount)) * Decimal(people)
        if count >= 2 and total > effective_cap:
            return violation(
                self.code,
                Severity.HIGH,
                (
                    f"Split transactions at {context.merchant} on "
                    f"{context.expense_date.isoformat()} sum to {total:.2f} "
                    f"which exceeds cap {effective_cap:.2f}"
                ),
            )
        return None
