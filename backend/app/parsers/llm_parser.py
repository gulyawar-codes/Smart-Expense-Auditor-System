import json
import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError

from pydantic import ValidationError

from app.domain.parsed_receipt import ParsedReceipt
from app.parsers.base import IReceiptParser, ReceiptParseError

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-2.0-flash"
DEFAULT_TIMEOUT_SECONDS = 15
FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
INR_ALIASES = {"INR", "RS", "RS.", "₹"}

RECEIPT_PROMPT = """Extract receipt fields and return JSON only.
Use exactly these keys: merchant, expense_date, amount, currency, category, detected_risk_hints.
Rules:
- currency must be INR
- category must be one of CAB_FUEL, FOOD, CLIENT_MEAL, TRAINING, BUSINESS, MISC
- expense_date must be YYYY-MM-DD
- amount must be a number greater than 0
- detected_risk_hints must be a list of strings
- do not add extra commentary
Receipt text:
"""


class LLMReceiptParser(IReceiptParser):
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

    def parse(self, raw_text: str) -> ParsedReceipt:
        if raw_text is None or not str(raw_text).strip():
            raise ReceiptParseError("Receipt text is empty")

        response_text = self._complete_prompt(RECEIPT_PROMPT + str(raw_text))
        payload = self._load_json(response_text)
        normalized = self._normalize_payload(payload)
        try:
            return ParsedReceipt.model_validate(normalized)
        except ValidationError:
            raise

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
                raise ReceiptParseError("LLM returned an empty response")
            return text

        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(_generate)
                return future.result(timeout=self._timeout_seconds)
        except FuturesTimeoutError as exc:
            raise ReceiptParseError("LLM request timed out") from exc

    def _get_client(self):
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def _load_json(self, response_text: str) -> dict:
        cleaned = self._strip_markdown_fences(response_text)
        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise ReceiptParseError("LLM returned invalid JSON") from exc
        if not isinstance(payload, dict):
            raise ReceiptParseError("LLM JSON must be an object")
        return payload

    def _strip_markdown_fences(self, response_text: str) -> str:
        text = (response_text or "").strip()
        if text.startswith("```"):
            text = FENCE_RE.sub("", text).strip()
            if text.lower().startswith("json"):
                text = text[4:].strip()
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start : end + 1]
        return text

    def _normalize_payload(self, payload: dict) -> dict:
        normalized = dict(payload)
        currency = normalized.get("currency")
        if isinstance(currency, str):
            token = currency.strip().upper()
            if token in INR_ALIASES or currency.strip() == "₹":
                normalized["currency"] = "INR"
        category = normalized.get("category")
        if isinstance(category, str):
            normalized["category"] = category.strip().upper()
        return normalized
