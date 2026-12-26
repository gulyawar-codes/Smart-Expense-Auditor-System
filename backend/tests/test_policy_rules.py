from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext, merchant_match_key
from app.rules.engine import build_default_engine
from app.domain.enums import Severity

WEEKDAY = date(2026, 12, 4)  # Friday
SATURDAY = date(2026, 12, 5)


@dataclass
class FakeLimit:
    max_amount: Decimal
    allow_weekend: bool


class FakePolicyStore:
    def __init__(self, limits: dict[tuple[str, str], FakeLimit] | None = None) -> None:
        self.limits = limits or {
            ("JUNIOR", "FOOD"): FakeLimit(Decimal("5000.00"), False),
            ("JUNIOR", "CAB_FUEL"): FakeLimit(Decimal("3000.00"), True),
        }

    def get_limit(self, grade: str, category: str) -> FakeLimit | None:
        return self.limits.get((grade, category))


class FakeClaimStore:
    def __init__(self, claims: list[SimpleNamespace] | None = None) -> None:
        self.claims = claims or []

    def find_duplicates(
        self,
        employee_id: int,
        merchant_key: str,
        expense_date: date,
        amount: Decimal,
        receipt_hash: str | None,
        exclude_claim_id: int | None,
    ) -> list[SimpleNamespace]:
        matches: list[SimpleNamespace] = []
        for claim in self.claims:
            if claim.employee_id != employee_id or claim.status == "REJECTED":
                continue
            if exclude_claim_id is not None and claim.id == exclude_claim_id:
                continue
            same_identity = (
                merchant_match_key(claim.merchant) == merchant_key
                and claim.expense_date == expense_date
                and Decimal(str(claim.amount)) == amount
            )
            same_hash = bool(receipt_hash) and claim.receipt_hash == receipt_hash
            if same_identity or same_hash:
                matches.append(claim)
        return matches

    def list_same_day_merchant_claims(
        self,
        employee_id: int,
        merchant_key: str,
        expense_date: date,
    ) -> list[SimpleNamespace]:
        return [
            claim
            for claim in self.claims
            if claim.employee_id == employee_id
            and claim.status != "REJECTED"
            and merchant_match_key(claim.merchant) == merchant_key
            and claim.expense_date == expense_date
        ]


def _claim(
    *,
    claim_id: int,
    merchant: str,
    amount: str,
    expense_date: date = WEEKDAY,
    status: str = "SUBMITTED",
    receipt_hash: str | None = None,
    employee_id: int = 102,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=claim_id,
        employee_id=employee_id,
        merchant=merchant,
        amount=Decimal(amount),
        expense_date=expense_date,
        status=status,
        receipt_hash=receipt_hash,
    )


def _context(
    *,
    merchant: str = "Uber",
    expense_date: date = WEEKDAY,
    amount: str = "1200.00",
    category: str = "CAB_FUEL",
    raw_text: str = "UBER TRIP",
    receipt_hash: str | None = None,
    claim_id: int | None = None,
    grade: str = "JUNIOR",
    policy: FakePolicyStore | None = None,
    claims: FakeClaimStore | None = None,
) -> RuleContext:
    policy_store = policy or FakePolicyStore()
    claim_store = claims or FakeClaimStore()
    return RuleContext(
        employee_id=102,
        grade=grade,
        merchant=merchant,
        expense_date=expense_date,
        amount=Decimal(amount),
        category=category,
        raw_text=raw_text,
        receipt_hash=receipt_hash,
        claim_id=claim_id,
        get_limit=policy_store.get_limit,
        find_duplicates=claim_store.find_duplicates,
        list_same_day_merchant_claims=claim_store.list_same_day_merchant_claims,
    )


def _codes(violations: list[RuleViolation]) -> list[str]:
    return [item.rule_code for item in violations]


def test_clean_weekday_uber_has_no_flags() -> None:
    engine = build_default_engine()
    violations = engine.run(_context())
    assert violations == []


def test_junior_meal_over_cap_fires() -> None:
    engine = build_default_engine()
    violations = engine.run(
        _context(merchant="Taj Cafe", amount="5000.01", category="FOOD", raw_text="TAJ CAFE")
    )
    assert "CATEGORY_CAP" in _codes(violations)


def test_shared_cab_under_per_person_cap_is_silent() -> None:
    engine = build_default_engine()
    violations = engine.run(
        _context(amount="4000.00", category="CAB_FUEL")
    )
    # Default context has no_of_people=1, so 4000 exceeds junior cab cap.
    assert "CATEGORY_CAP" in _codes(violations)

    shared = _context(amount="4000.00", category="CAB_FUEL")
    shared.no_of_people = 2
    shared_violations = engine.run(shared)
    assert "CATEGORY_CAP" not in _codes(shared_violations)


def test_junior_meal_equal_to_cap_is_silent() -> None:
    engine = build_default_engine()
    violations = engine.run(
        _context(merchant="Taj Cafe", amount="5000.00", category="FOOD", raw_text="TAJ CAFE")
    )
    assert "CATEGORY_CAP" not in _codes(violations)


def test_second_identical_meal_is_duplicate() -> None:
    store = FakeClaimStore(
        [_claim(claim_id=1, merchant="Taj Cafe", amount="1200.00")]
    )
    engine = build_default_engine()
    violations = engine.run(
        _context(
            merchant="Taj Cafe",
            amount="1200.00",
            category="FOOD",
            raw_text="TAJ CAFE",
            claims=store,
        )
    )
    assert "DUPLICATE_CLAIM" in _codes(violations)


def test_second_taj_cafe_meal_triggers_split() -> None:
    store = FakeClaimStore(
        [_claim(claim_id=1, merchant="Taj Cafe", amount="4800.00")]
    )
    engine = build_default_engine()
    first = engine.run(
        _context(
            merchant="Taj Cafe",
            amount="4800.00",
            category="FOOD",
            raw_text="TAJ CAFE",
            claims=FakeClaimStore(),
        )
    )
    second = engine.run(
        _context(
            merchant="Taj Cafe",
            amount="4800.00",
            category="FOOD",
            raw_text="TAJ CAFE",
            claims=store,
        )
    )
    assert "SPLIT_TRANSACTION" not in _codes(first)
    assert "SPLIT_TRANSACTION" in _codes(second)


def test_junior_saturday_meal_fires_weekend() -> None:
    engine = build_default_engine()
    violations = engine.run(
        _context(
            merchant="Taj Cafe",
            expense_date=SATURDAY,
            amount="1200.00",
            category="FOOD",
            raw_text="TAJ CAFE",
        )
    )
    assert "WEEKEND_SPEND" in _codes(violations)


def test_junior_saturday_travel_under_cap_skips_weekend() -> None:
    engine = build_default_engine()
    violations = engine.run(
        _context(expense_date=SATURDAY, amount="1200.00", category="CAB_FUEL")
    )
    assert "WEEKEND_SPEND" not in _codes(violations)


def test_gift_card_text_fires_restricted() -> None:
    engine = build_default_engine()
    violations = engine.run(_context(raw_text="UBER TRIP Gift Card"))
    assert "RESTRICTED_ITEM" in _codes(violations)


def test_wineglass_does_not_match_wine() -> None:
    engine = build_default_engine()
    violations = engine.run(_context(raw_text="UBER TRIP wineglass"))
    assert "RESTRICTED_ITEM" not in _codes(violations)


def test_merchant_match_is_case_insensitive() -> None:
    store = FakeClaimStore(
        [_claim(claim_id=1, merchant="Taj Cafe", amount="1200.00")]
    )
    engine = build_default_engine()
    violations = engine.run(
        _context(
            merchant="taj cafe",
            amount="1200.00",
            category="FOOD",
            raw_text="taj cafe",
            claims=store,
        )
    )
    assert "DUPLICATE_CLAIM" in _codes(violations)


def test_rejected_identical_claim_is_not_duplicate() -> None:
    store = FakeClaimStore(
        [_claim(claim_id=1, merchant="Taj Cafe", amount="1200.00", status="REJECTED")]
    )
    engine = build_default_engine()
    violations = engine.run(
        _context(
            merchant="Taj Cafe",
            amount="1200.00",
            category="FOOD",
            raw_text="TAJ CAFE",
            claims=store,
        )
    )
    assert "DUPLICATE_CLAIM" not in _codes(violations)


def test_dummy_rule_registers_without_editing_existing_rules() -> None:
    class AlwaysFlagRule(BasePolicyRule):
        code = "ALWAYS_FLAG"

        def evaluate(self, context: RuleContext) -> RuleViolation | None:
            return violation(self.code, Severity.LOW, "Always flagged")

    engine = build_default_engine()
    engine.register(AlwaysFlagRule())
    violations = engine.run(_context())
    assert "ALWAYS_FLAG" in _codes(violations)


def test_missing_policy_row_fires_configuration_cap() -> None:
    engine = build_default_engine()
    violations = engine.run(
        _context(category="TRAINING", policy=FakePolicyStore(limits={}))
    )
    cap = next(item for item in violations if item.rule_code == "CATEGORY_CAP")
    assert cap.severity == "HIGH"
    assert "No policy limit configured" in cap.message


def test_weekend_and_cap_both_returned() -> None:
    engine = build_default_engine()
    violations = engine.run(
        _context(
            merchant="Taj Cafe",
            expense_date=SATURDAY,
            amount="5000.01",
            category="FOOD",
            raw_text="TAJ CAFE",
        )
    )
    assert set(_codes(violations)) >= {"CATEGORY_CAP", "WEEKEND_SPEND"}


def test_giftcard_and_restricted_word_in_merchant() -> None:
    engine = build_default_engine()
    compact = engine.run(_context(raw_text="OFFICE GiftCard"))
    merchant_only = engine.run(_context(merchant="Wine Shop", raw_text="OFFICE MART"))
    assert "RESTRICTED_ITEM" in _codes(compact)
    assert "RESTRICTED_ITEM" in _codes(merchant_only)


def test_rule_classes_do_not_hardcode_cap_amounts() -> None:
    from pathlib import Path

    rules_dir = Path(__file__).resolve().parents[1] / "app" / "rules"
    for path in rules_dir.glob("*.py"):
        contents = path.read_text(encoding="utf-8")
        assert "5000" not in contents
        assert "3000" not in contents
