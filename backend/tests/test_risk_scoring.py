from app.rules.base import RuleViolation
from app.scoring.risk_scorer import RiskScorer


def _flag(code: str) -> RuleViolation:
    return RuleViolation(rule_code=code, severity="MEDIUM", message=code)


def test_each_rule_weight() -> None:
    scorer = RiskScorer()
    assert scorer.score([_flag("CATEGORY_CAP")]) == 40
    assert scorer.score([_flag("DUPLICATE_CLAIM")]) == 40
    assert scorer.score([_flag("SPLIT_TRANSACTION")]) == 50
    assert scorer.score([_flag("WEEKEND_SPEND")]) == 10
    assert scorer.score([_flag("RESTRICTED_ITEM")]) == 25
    assert scorer.score([_flag("AMOUNT_MISMATCH")]) == 40
    assert scorer.score([_flag("DATE_MISMATCH")]) == 35
    assert scorer.score([_flag("MERCHANT_MISMATCH")]) == 20
    assert scorer.score([_flag("CATEGORY_MISMATCH")]) == 10
    assert scorer.score([_flag("RECEIPT_UNVERIFIED")]) == 25


def test_two_flags_are_summed() -> None:
    scorer = RiskScorer()
    assert scorer.score([_flag("CATEGORY_CAP"), _flag("WEEKEND_SPEND")]) == 50


def test_score_is_capped_at_100() -> None:
    scorer = RiskScorer()
    score = scorer.score(
        [
            _flag("SPLIT_TRANSACTION"),
            _flag("CATEGORY_CAP"),
            _flag("DUPLICATE_CLAIM"),
        ]
    )
    assert score == 100


def test_unknown_rule_code_scores_zero() -> None:
    scorer = RiskScorer()
    assert scorer.score([_flag("ALWAYS_FLAG")]) == 0
