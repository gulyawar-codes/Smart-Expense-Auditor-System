import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from typing import Any

from app.summarizers.base import IAuditSummarizer

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-2.0-flash"
DEFAULT_TIMEOUT_SECONDS = 15


class LLMAuditSummarizer(IAuditSummarizer):
    def __init__(
        self,
        api_key: str,
        model_name: str = DEFAULT_GEMINI_MODEL,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        complete: Callable[[str], str] | None = None,
    ) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._timeout_seconds = timeout_seconds
        self._complete = complete
        self._client = None

    def summarize(self, claim: Any, flags: list[Any], score: int) -> str:
        prompt = self._build_prompt(claim, flags, score)
        text = self._complete_prompt(prompt).strip()
        if not text:
            raise ValueError("LLM summary was empty")
        return text

    def _complete_prompt(self, prompt: str) -> str:
        if self._complete is not None:
            return self._complete(prompt)
        return self._call_gemini(prompt)

    def _call_gemini(self, prompt: str) -> str:
        client = self._get_client()

        def _generate() -> str:
            response = client.models.generate_content(
                model=self._model_name,
                contents=prompt,
            )
            text = getattr(response, "text", None)
            if not text:
                raise ValueError("LLM summary was empty")
            return text

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_generate)
            try:
                return future.result(timeout=self._timeout_seconds)
            except FuturesTimeoutError as exc:
                raise TimeoutError("LLM summary timed out") from exc

    def _get_client(self):
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def _build_prompt(self, claim: Any, flags: list[Any], score: int) -> str:
        flag_lines = []
        for flag in flags:
            flag_lines.append(
                f"- {getattr(flag, 'rule_code', '')}: {getattr(flag, 'message', '')}"
            )
        flags_text = "\n".join(flag_lines) if flag_lines else "- none"
        return (
            "Write exactly two sentences summarizing this flagged expense claim.\n"
            "Use only the facts below. Do not add new facts, accusations, or employee history.\n"
            "Do not give approve or reject advice beyond restating the flags.\n"
            f"Merchant: {getattr(claim, 'merchant', '')}\n"
            f"Date: {getattr(claim, 'expense_date', '')}\n"
            f"Amount: {getattr(claim, 'amount', '')}\n"
            f"Category: {getattr(claim, 'category', '')}\n"
            f"Score: {score}\n"
            f"Flags:\n{flags_text}\n"
        )
