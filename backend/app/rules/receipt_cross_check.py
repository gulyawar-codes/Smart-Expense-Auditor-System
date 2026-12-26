from app.domain.enums import Severity
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext, merchant_match_key


class AmountMismatchRule(BasePolicyRule):
    code = "AMOUNT_MISMATCH"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.parse_status != "PARSED" or context.parsed_amount is None:
            return None
        if context.amount != context.parsed_amount:
            return violation(
                self.code,
                Severity.HIGH,
                (
                    f"Claimed amount {context.amount:.2f} does not match "
                    f"receipt amount {context.parsed_amount:.2f}"
                ),
            )
        return None


class DateMismatchRule(BasePolicyRule):
    code = "DATE_MISMATCH"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.parse_status != "PARSED" or context.parsed_expense_date is None:
            return None
        if context.expense_date != context.parsed_expense_date:
            return violation(
                self.code,
                Severity.HIGH,
                (
                    f"Claimed date {context.expense_date.isoformat()} does not match "
                    f"receipt date {context.parsed_expense_date.isoformat()}"
                ),
            )
        return None


class MerchantMismatchRule(BasePolicyRule):
    code = "MERCHANT_MISMATCH"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.parse_status != "PARSED" or not context.parsed_merchant:
            return None
        if merchant_match_key(context.merchant) != merchant_match_key(context.parsed_merchant):
            return violation(
                self.code,
                Severity.MEDIUM,
                (
                    f"Claimed merchant {context.merchant} does not match "
                    f"receipt merchant {context.parsed_merchant}"
                ),
            )
        return None


class CategoryMismatchRule(BasePolicyRule):
    code = "CATEGORY_MISMATCH"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.parse_status != "PARSED" or not context.parsed_category:
            return None
        if context.category != context.parsed_category:
            return violation(
                self.code,
                Severity.LOW,
                (
                    f"Claimed category {context.category} does not match "
                    f"receipt category {context.parsed_category}"
                ),
            )
        return None


class ReceiptUnverifiedRule(BasePolicyRule):
    code = "RECEIPT_UNVERIFIED"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if context.parse_status != "FAILED":
            return None
        return violation(
            self.code,
            Severity.MEDIUM,
            "Receipt was attached but could not be read. Details were entered manually.",
        )
