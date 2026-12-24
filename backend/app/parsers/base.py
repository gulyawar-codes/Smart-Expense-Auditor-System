from abc import ABC, abstractmethod

from app.domain.parsed_receipt import ParsedReceipt


class ReceiptParseError(Exception):
    """Raised when required receipt fields cannot be extracted."""


class IReceiptParser(ABC):
    @abstractmethod
    def parse(self, raw_text: str) -> ParsedReceipt:
        raise NotImplementedError
