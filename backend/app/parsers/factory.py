import logging

from app.core.config import Settings
from app.parsers.base import IReceiptParser
from app.parsers.fallback_parser import FallbackReceiptParser
from app.parsers.llm_parser import DEFAULT_GEMINI_MODEL, LLMReceiptParser
from app.parsers.regex_parser import RegexFallbackParser

logger = logging.getLogger(__name__)


def build_receipt_parser(settings: Settings) -> IReceiptParser:
    mode = (settings.ai_mode or "offline").strip().lower()
    regex_parser = RegexFallbackParser()

    if mode == "offline":
        return regex_parser

    if mode == "gemini":
        api_key = (settings.gemini_api_key or "").strip()
        if not api_key:
            logger.info("GEMINI_API_KEY is missing; using regex receipt parser")
            return regex_parser
        model_name = getattr(settings, "gemini_model", DEFAULT_GEMINI_MODEL) or DEFAULT_GEMINI_MODEL
        primary = LLMReceiptParser(api_key=api_key, model_name=model_name)
        return FallbackReceiptParser(primary=primary, fallback=regex_parser)

    if mode in {"groq", "ollama"}:
        logger.info("%s receipt parser is not wired; using regex parser", mode)
        return regex_parser

    logger.info("Unknown AI_MODE=%s; using regex receipt parser", mode)
    return regex_parser
