from app.domain.enums import ClaimStatus

ALLOWED_TRANSITIONS: frozenset[tuple[str, str]] = frozenset(
    {
        (ClaimStatus.SUBMITTED, ClaimStatus.AUTO_APPROVED),
        (ClaimStatus.SUBMITTED, ClaimStatus.FLAGGED_FOR_AUDIT),
        (ClaimStatus.FLAGGED_FOR_AUDIT, ClaimStatus.MANAGER_APPROVED),
        (ClaimStatus.FLAGGED_FOR_AUDIT, ClaimStatus.REJECTED),
    }
)


class IllegalTransitionError(Exception):
    def __init__(self, from_status: str, to_status: str) -> None:
        self.from_status = from_status
        self.to_status = to_status
        super().__init__(f"Illegal claim transition: {from_status} -> {to_status}")


class ClaimStateMachine:
    """Owns every claim status change. Persistence and audit writes stay in the service."""

    def can_transition(self, from_status: str | None, to_status: str | None) -> bool:
        if from_status is None or to_status is None:
            return False
        source = str(from_status)
        target = str(to_status)
        if not source or not target:
            return False
        if source == target:
            return False
        return (source, target) in ALLOWED_TRANSITIONS

    def transition(self, claim: object, to_status: str) -> object:
        from_status = getattr(claim, "status", None)
        if not self.can_transition(from_status, to_status):
            raise IllegalTransitionError(str(from_status), str(to_status))
        claim.status = to_status
        return claim
