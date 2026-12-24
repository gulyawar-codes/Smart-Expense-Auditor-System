import logging
from typing import Any

from app.summarizers.base import IAuditSummarizer

logger = logging.getLogger(__name__)


class FallbackAuditSummarizer(IAuditSummarizer):
    def __init__(self, primary: IAuditSummarizer, fallback: IAuditSummarizer) -> None:
        self.primary = primary
        self.fallback = fallback

    def summarize(self, claim: Any, flags: list[Any], score: int) -> str:
        try:
            text = (self.primary.summarize(claim, flags, score) or "").strip()
            if text:
                return text
            logger.warning("Primary audit summarizer returned empty text; using template")
        except Exception as exc:
            logger.warning(
                "Primary audit summarizer failed (%s); using template",
                type(exc).__name__,
            )
        return self.fallback.summarize(claim, flags, score)
