from pathlib import Path
from types import SimpleNamespace

import pytest

from app.domain.enums import ClaimStatus
from app.workflow.claim_state_machine import ClaimStateMachine, IllegalTransitionError

MACHINE = ClaimStateMachine()
STATUSES = [
    ClaimStatus.SUBMITTED,
    ClaimStatus.AUTO_APPROVED,
    ClaimStatus.FLAGGED_FOR_AUDIT,
    ClaimStatus.MANAGER_APPROVED,
    ClaimStatus.REJECTED,
]
LEGAL_TRANSITIONS = [
    (ClaimStatus.SUBMITTED, ClaimStatus.AUTO_APPROVED),
    (ClaimStatus.SUBMITTED, ClaimStatus.FLAGGED_FOR_AUDIT),
    (ClaimStatus.FLAGGED_FOR_AUDIT, ClaimStatus.MANAGER_APPROVED),
    (ClaimStatus.FLAGGED_FOR_AUDIT, ClaimStatus.REJECTED),
]
ILLEGAL_TRANSITIONS = [
    (ClaimStatus.SUBMITTED, ClaimStatus.SUBMITTED),
    (ClaimStatus.SUBMITTED, ClaimStatus.REJECTED),
    (ClaimStatus.SUBMITTED, ClaimStatus.MANAGER_APPROVED),
    (ClaimStatus.AUTO_APPROVED, ClaimStatus.SUBMITTED),
    (ClaimStatus.AUTO_APPROVED, ClaimStatus.AUTO_APPROVED),
    (ClaimStatus.AUTO_APPROVED, ClaimStatus.FLAGGED_FOR_AUDIT),
    (ClaimStatus.AUTO_APPROVED, ClaimStatus.MANAGER_APPROVED),
    (ClaimStatus.AUTO_APPROVED, ClaimStatus.REJECTED),
    (ClaimStatus.FLAGGED_FOR_AUDIT, ClaimStatus.SUBMITTED),
    (ClaimStatus.FLAGGED_FOR_AUDIT, ClaimStatus.AUTO_APPROVED),
    (ClaimStatus.FLAGGED_FOR_AUDIT, ClaimStatus.FLAGGED_FOR_AUDIT),
    (ClaimStatus.MANAGER_APPROVED, ClaimStatus.SUBMITTED),
    (ClaimStatus.MANAGER_APPROVED, ClaimStatus.AUTO_APPROVED),
    (ClaimStatus.MANAGER_APPROVED, ClaimStatus.FLAGGED_FOR_AUDIT),
    (ClaimStatus.MANAGER_APPROVED, ClaimStatus.MANAGER_APPROVED),
    (ClaimStatus.MANAGER_APPROVED, ClaimStatus.REJECTED),
    (ClaimStatus.REJECTED, ClaimStatus.SUBMITTED),
    (ClaimStatus.REJECTED, ClaimStatus.AUTO_APPROVED),
    (ClaimStatus.REJECTED, ClaimStatus.FLAGGED_FOR_AUDIT),
    (ClaimStatus.REJECTED, ClaimStatus.MANAGER_APPROVED),
    (ClaimStatus.REJECTED, ClaimStatus.REJECTED),
    ("FOO", ClaimStatus.REJECTED),
    (ClaimStatus.FLAGGED_FOR_AUDIT, "DONE"),
    ("", ClaimStatus.REJECTED),
    (ClaimStatus.FLAGGED_FOR_AUDIT, ""),
    ("flagged_for_audit", ClaimStatus.REJECTED),
]


def _claim(status: str) -> SimpleNamespace:
    return SimpleNamespace(status=status)


@pytest.mark.parametrize(("from_status", "to_status"), LEGAL_TRANSITIONS)
def test_legal_transitions_succeed(from_status: str, to_status: str) -> None:
    claim = _claim(from_status)
    assert MACHINE.can_transition(from_status, to_status) is True
    result = MACHINE.transition(claim, to_status)
    assert result is claim
    assert claim.status == to_status


@pytest.mark.parametrize(("from_status", "to_status"), ILLEGAL_TRANSITIONS)
def test_illegal_transitions_raise(from_status: str, to_status: str) -> None:
    claim = _claim(from_status)
    assert MACHINE.can_transition(from_status, to_status) is False
    with pytest.raises(IllegalTransitionError) as exc_info:
        MACHINE.transition(claim, to_status)
    assert exc_info.value.from_status == str(from_status)
    assert exc_info.value.to_status == str(to_status)
    assert claim.status == from_status


@pytest.mark.parametrize("to_status", STATUSES)
def test_rejected_cannot_move_anywhere(to_status: str) -> None:
    claim = _claim(ClaimStatus.REJECTED)
    with pytest.raises(IllegalTransitionError):
        MACHINE.transition(claim, to_status)
    assert claim.status == ClaimStatus.REJECTED


def test_machine_source_has_no_fastapi_or_sql_imports() -> None:
    source = Path(__file__).resolve().parents[1] / "app" / "workflow" / "claim_state_machine.py"
    text = source.read_text(encoding="utf-8")
    assert "fastapi" not in text.lower()
    assert "sqlalchemy" not in text.lower()
    assert "app.models" not in text
    assert "app.db" not in text
