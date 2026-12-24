from typing import Any

from app.summarizers.base import IAuditSummarizer

SEVERITY_RANK = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}


class TemplateSummarizer(IAuditSummarizer):
    def summarize(self, claim: Any, flags: list[Any], score: int) -> str:
        band = self._highest_severity(flags)
        sentence_one = f"Flagged as {band} risk (Score: {score}/100)."
        fact_parts = [self._flag_message(flag) for flag in flags if self._flag_message(flag)]
        merchant = getattr(claim, "merchant", "")
        expense_date = getattr(claim, "expense_date", "")
        amount = getattr(claim, "amount", "")
        fact_parts.append(f"{merchant} on {expense_date} amount {amount}")
        sentence_two = " ".join(str(part) for part in fact_parts if str(part).strip())
        if not sentence_two.endswith("."):
            sentence_two = f"{sentence_two}."
        return f"{sentence_one} {sentence_two}"

    def _highest_severity(self, flags: list[Any]) -> str:
        highest = "LOW"
        highest_rank = 0
        for flag in flags:
            severity = str(getattr(flag, "severity", "") or "").upper()
            rank = SEVERITY_RANK.get(severity, 0)
            if rank > highest_rank:
                highest = severity
                highest_rank = rank
        return highest

    def _flag_message(self, flag: Any) -> str:
        return str(getattr(flag, "message", "") or "").strip()
