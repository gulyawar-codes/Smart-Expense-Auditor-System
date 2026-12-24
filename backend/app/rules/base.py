from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.domain.enums import Severity
from app.rules.context import RuleContext


@dataclass(frozen=True)
class RuleViolation:
    rule_code: str
    severity: str
    message: str


class BasePolicyRule(ABC):
    code: str

    @abstractmethod
    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        raise NotImplementedError


def violation(rule_code: str, severity: Severity, message: str) -> RuleViolation:
    return RuleViolation(rule_code=rule_code, severity=str(severity), message=message)
