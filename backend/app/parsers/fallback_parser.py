import logging

from app.domain.parsed_receipt import ParsedReceipt
from app.parsers.base import IReceiptParser, ReceiptParseError

logger = logging.getLogger(__name__)


class FallbackReceiptParser(IReceiptParser):
    def __init__(self, primary: IReceiptParser, fallback: IReceiptParser) -> None:
        self.primary = primary
        self.fallback = fallback

    def parse(self, raw_text: str) -> ParsedReceipt:
        try:
            return self.primary.parse(raw_text)
        except Exception as exc:
            logger.warning(
                "Primary receipt parser failed (%s); using fallback parser",
                type(exc).__name__,
            )
            try:
                return self.fallback.parse(raw_text)
            except ReceiptParseError:
                raise
            except Exception as fallback_exc:
                raise ReceiptParseError(
                    "Receipt could not be parsed by primary or fallback parser"
                ) from fallback_exc
