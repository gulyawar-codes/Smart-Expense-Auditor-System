from abc import ABC, abstractmethod


class ReceiptIngestError(Exception):
    """Raised when a receipt file cannot be validated, stored, or read."""


class IOcrReader(ABC):
    @abstractmethod
    def read(self, file_path: str) -> str:
        raise NotImplementedError
