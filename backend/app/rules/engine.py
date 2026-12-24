from app.rules.base import BasePolicyRule, RuleViolation
from app.rules.category_cap import CategoryCapRule
from app.rules.context import RuleContext
from app.rules.duplicate_claim import DuplicateClaimRule
from app.rules.restricted_item import RestrictedItemRule
from app.rules.split_transaction import SplitTransactionRule
from app.rules.weekend_spend import WeekendSpendRule


class PolicyEngine:
    def __init__(self) -> None:
        self._rules: list[BasePolicyRule] = []

    def register(self, rule: BasePolicyRule) -> None:
        self._rules.append(rule)

    def run(self, context: RuleContext) -> list[RuleViolation]:
        violations: list[RuleViolation] = []
        for rule in self._rules:
            result = rule.evaluate(context)
            if result is not None:
                violations.append(result)
        return violations


def build_default_engine() -> PolicyEngine:
    engine = PolicyEngine()
    engine.register(CategoryCapRule())
    engine.register(DuplicateClaimRule())
    engine.register(SplitTransactionRule())
    engine.register(WeekendSpendRule())
    engine.register(RestrictedItemRule())
    return engine
