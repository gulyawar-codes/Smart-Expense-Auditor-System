import logging

from app.core.config import Settings
from app.summarizers.base import IAuditSummarizer
from app.summarizers.fallback_summarizer import FallbackAuditSummarizer
from app.summarizers.llm_summarizer import DEFAULT_GEMINI_MODEL, LLMAuditSummarizer
from app.summarizers.template_summarizer import TemplateSummarizer

logger = logging.getLogger(__name__)


def build_audit_summarizer(settings: Settings) -> IAuditSummarizer:
    mode = (settings.ai_mode or "offline").strip().lower()
    template = TemplateSummarizer()

    if mode == "offline":
        return template

    if mode == "gemini":
        api_key = (settings.gemini_api_key or "").strip()
        if not api_key:
            logger.info("GEMINI_API_KEY is missing; using template summarizer")
            return template
        model_name = getattr(settings, "gemini_model", DEFAULT_GEMINI_MODEL) or DEFAULT_GEMINI_MODEL
        primary = LLMAuditSummarizer(api_key=api_key, model_name=model_name)
        return FallbackAuditSummarizer(primary=primary, fallback=template)

    if mode in {"groq", "ollama"}:
        logger.info("%s summarizer is not wired; using template summarizer", mode)
        return template

    logger.info("Unknown AI_MODE=%s; using template summarizer", mode)
    return template
