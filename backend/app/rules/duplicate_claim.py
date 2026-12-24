from app.domain.enums import Severity
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext


class DuplicateClaimRule(BasePolicyRule):
    code = "DUPLICATE_CLAIM"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.find_duplicates is None:
            return None

        matches = context.find_duplicates(
            employee_id=context.employee_id,
            merchant_key=context.merchant_key,
            expense_date=context.expense_date,
            amount=context.amount,
            receipt_hash=context.receipt_hash,
            exclude_claim_id=context.claim_id,
        )
        if not matches:
            return None

        return violation(
            self.code,
            Severity.HIGH,
            (
                f"Duplicate claim for {context.merchant} on {context.expense_date.isoformat()} "
                f"amount {context.amount:.2f}"
            ),
        )
