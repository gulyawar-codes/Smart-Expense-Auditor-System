from abc import ABC, abstractmethod
from typing import Any


class IAuditSummarizer(ABC):
    @abstractmethod
    def summarize(self, claim: Any, flags: list[Any], score: int) -> str:
        raise NotImplementedError
