from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import not_found_exception
from app.domain.enums import ClaimStatus, Grade
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.employee import Employee
from app.models.expense_claim import ExpenseClaim
from app.ocr.base import IOcrReader, ReceiptIngestError
from app.ocr.file_store import ingest_receipt_file, resolve_upload_dir
from app.parsers.base import IReceiptParser, ReceiptParseError
from app.repositories.audit_flag_repository import AuditFlagRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.repositories.policy_repository import PolicyRepository
from app.rules.context import RuleContext
from app.rules.engine import PolicyEngine
from app.schemas.claims import (
    AuditLogEntryResponse,
    ClaimDetailResponse,
    ClaimFlagResponse,
    ClaimResponse,
    ReviewRequest,
)
from app.scoring.risk_scorer import RiskScorer
from app.summarizers.base import IAuditSummarizer
from app.summarizers.template_summarizer import TemplateSummarizer
from app.workflow.claim_state_machine import ClaimStateMachine, IllegalTransitionError

SYSTEM_ACTOR_ID = 1


class _MemoryUpload:
    def __init__(self, filename: str | None, content_type: str | None, data: bytes) -> None:
        self.filename = filename
        self.content_type = content_type
        self.data = data


def auto_decision_status(score: int) -> str:
    if score == 0:
        return ClaimStatus.AUTO_APPROVED
    return ClaimStatus.FLAGGED_FOR_AUDIT


class ExpenseAuditService:
    def __init__(
        self,
        session: Session,
        employee_repo: EmployeeRepository,
        expense_repo: ExpenseRepository,
        parser: IReceiptParser,
        ocr_reader: IOcrReader,
        engine: PolicyEngine,
        scorer: RiskScorer,
        summarizer: IAuditSummarizer,
        policy_repo: PolicyRepository,
        audit_flag_repo: AuditFlagRepository,
        audit_log_repo: AuditLogRepository,
    ) -> None:
        self.session = session
        self.employee_repo = employee_repo
        self.expense_repo = expense_repo
        self.parser = parser
        self.ocr_reader = ocr_reader
        self.engine = engine
        self.scorer = scorer
        self.summarizer = summarizer
        self.policy_repo = policy_repo
        self.audit_flag_repo = audit_flag_repo
        self.audit_log_repo = audit_log_repo
        self.state_machine = ClaimStateMachine()

    def submit_from_text(self, employee_id: int, raw_text: str) -> ClaimResponse:
        employee = self._require_employee(employee_id)
        cleaned = (raw_text or "").strip()
        if not cleaned:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="raw_text is required",
            )

        parsed = self._parse_receipt(cleaned)
        claim = ExpenseClaim(
            employee_id=employee_id,
            merchant=parsed.merchant,
            expense_date=parsed.expense_date,
            amount=parsed.amount,
            currency=parsed.currency,
            category=str(parsed.category),
            raw_text=cleaned,
            receipt_path=None,
            receipt_hash=None,
            status=ClaimStatus.SUBMITTED,
            risk_score=0,
            ai_summary=None,
        )
        return self._save_and_decide(claim, employee)

    async def submit_from_file(self, employee_id: int, upload: UploadFile) -> ClaimResponse:
        employee = self._require_employee(employee_id)
        data = await upload.read()
        memory_upload = _MemoryUpload(upload.filename, upload.content_type, data)

        try:
            ingested = ingest_receipt_file(memory_upload, ocr_reader=self.ocr_reader)
        except ReceiptIngestError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        try:
            parsed = self._parse_receipt(ingested.raw_text)
        except HTTPException:
            self._delete_upload(ingested.receipt_path)
            raise

        claim = ExpenseClaim(
            employee_id=employee_id,
            merchant=parsed.merchant,
            expense_date=parsed.expense_date,
            amount=parsed.amount,
            currency=parsed.currency,
            category=str(parsed.category),
            raw_text=ingested.raw_text,
            receipt_path=ingested.receipt_path,
            receipt_hash=ingested.receipt_hash,
            status=ClaimStatus.SUBMITTED,
            risk_score=0,
            ai_summary=None,
        )
        try:
            return self._save_and_decide(claim, employee)
        except HTTPException:
            self._delete_upload(ingested.receipt_path)
            raise

    def list_for_employee(self, employee_id: int) -> list[ClaimResponse]:
        self._require_employee(employee_id)
        try:
            claims = self.expense_repo.list_by_employee(employee_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return [self._to_response(claim) for claim in claims]

    def list_claims(
        self,
        viewer_id: int,
        employee_id: int | None = None,
        status_filter: str | None = None,
    ) -> list[ClaimResponse]:
        if employee_id is None and status_filter is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="employee_id or status is required",
            )
        if status_filter is not None and status_filter not in {item.value for item in ClaimStatus}:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unknown status",
            )

        viewer = self._require_viewer(viewer_id)

        if employee_id is None:
            if viewer.grade != Grade.MANAGER:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only a manager can list claims by status",
                )
        else:
            self._require_employee(employee_id)
            if viewer.grade != Grade.MANAGER and viewer.id != employee_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employees can list only their own claims",
                )

        try:
            claims = self.expense_repo.list_filtered(
                employee_id=employee_id,
                status=status_filter,
            )
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return [self._to_response(claim) for claim in claims]

    def get_claim(self, claim_id: int, viewer_id: int) -> ClaimDetailResponse:
        viewer = self._require_viewer(viewer_id)
        claim = self._require_claim(claim_id)
        self._authorize_claim_view(viewer, claim)
        return self._to_detail(claim)

    def get_audit_log(self, claim_id: int, viewer_id: int) -> list[AuditLogEntryResponse]:
        viewer = self._require_viewer(viewer_id)
        claim = self._require_claim(claim_id)
        self._authorize_claim_view(viewer, claim)
        try:
            rows = self.audit_log_repo.list_by_claim(claim.id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc

        entries: list[AuditLogEntryResponse] = []
        for row in rows:
            actor = self.employee_repo.get_by_id(row.actor_id)
            entries.append(
                AuditLogEntryResponse(
                    id=row.id,
                    claim_id=row.claim_id,
                    from_status=row.from_status,
                    to_status=row.to_status,
                    actor_id=row.actor_id,
                    actor_name=actor.name if actor is not None else "",
                    note=row.note,
                    timestamp=row.timestamp,
                )
            )
        return entries

    def review_claim(self, claim_id: int, payload: ReviewRequest) -> ClaimResponse:
        try:
            claim = self.expense_repo.get_by_id(claim_id)
            if claim is None:
                raise not_found_exception("Claim not found")

            manager = self.employee_repo.get_by_id(payload.manager_id)
            if manager is None:
                raise not_found_exception("Manager not found")

            if manager.id == SYSTEM_ACTOR_ID or manager.grade != Grade.MANAGER:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only a manager can review a claim",
                )

            if manager.id == claim.employee_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers cannot review their own claims",
                )

            note = (payload.note or "").strip()
            if not note:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="note is required",
                )

            if payload.decision not in {"APPROVE", "REJECT"}:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="decision must be APPROVE or REJECT",
                )

            # Review has no row lock. Two managers deciding the same claim
            # at the same moment can race; the second commit may overwrite
            # or fail depending on transaction timing.
            if claim.status != ClaimStatus.FLAGGED_FOR_AUDIT:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Claim is not awaiting review",
                )

            target_status = (
                ClaimStatus.MANAGER_APPROVED
                if payload.decision == "APPROVE"
                else ClaimStatus.REJECTED
            )
            try:
                self.state_machine.transition(claim, target_status)
            except IllegalTransitionError as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Claim is not awaiting review",
                ) from exc

            self.audit_log_repo.add(
                ClaimAuditLog(
                    claim_id=claim.id,
                    from_status=ClaimStatus.FLAGGED_FOR_AUDIT,
                    to_status=target_status,
                    actor_id=payload.manager_id,
                    note=note,
                )
            )
            self.session.commit()
            self.session.refresh(claim)
        except HTTPException:
            self.session.rollback()
            raise
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        except Exception as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return self._to_response(claim)

    def _require_viewer(self, viewer_id: int) -> Employee:
        try:
            viewer = self.employee_repo.get_by_id(viewer_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if viewer is None:
            raise not_found_exception("Viewer not found")
        return viewer

    def _require_claim(self, claim_id: int) -> ExpenseClaim:
        try:
            claim = self.expense_repo.get_by_id(claim_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if claim is None:
            raise not_found_exception("Claim not found")
        return claim

    def _authorize_claim_view(self, viewer: Employee, claim: ExpenseClaim) -> None:
        if viewer.grade == Grade.MANAGER or viewer.id == claim.employee_id:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot view this claim",
        )

    def _require_employee(self, employee_id: int) -> Employee:
        try:
            employee = self.employee_repo.get_by_id(employee_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if employee is None:
            raise not_found_exception("Employee not found")
        return employee

    def _parse_receipt(self, raw_text: str):
        try:
            return self.parser.parse(raw_text)
        except ReceiptParseError as exc:
            detail = str(exc).strip() or "Receipt could not be parsed"
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=detail,
            ) from exc
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Receipt could not be parsed",
            ) from exc

    def _save_and_decide(self, claim: ExpenseClaim, employee: Employee) -> ClaimResponse:
        try:
            actor = self.employee_repo.get_by_id(SYSTEM_ACTOR_ID)
            if actor is None:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="System actor is not configured",
                )

            saved = self.expense_repo.add(claim)
            context = RuleContext(
                employee_id=saved.employee_id,
                grade=employee.grade,
                merchant=saved.merchant,
                expense_date=saved.expense_date,
                amount=saved.amount,
                category=saved.category,
                raw_text=saved.raw_text,
                receipt_hash=saved.receipt_hash,
                claim_id=saved.id,
                get_limit=self.policy_repo.get_limit,
                find_duplicates=self.expense_repo.find_duplicates,
                list_same_day_merchant_claims=self.expense_repo.list_same_day_merchant_claims,
            )
            violations = self.engine.run(context)
            score = self.scorer.score(violations)
            stored_flags: list[AuditFlag] = []
            for violation in violations:
                stored_flags.append(
                    self.audit_flag_repo.add(
                        AuditFlag(
                            claim_id=saved.id,
                            rule_code=violation.rule_code,
                            severity=violation.severity,
                            message=violation.message,
                        )
                    )
                )

            final_status = auto_decision_status(score)
            saved.risk_score = score
            self.state_machine.transition(saved, final_status)
            if score > 0:
                saved.ai_summary = self._summarize(saved, stored_flags, score)
            else:
                saved.ai_summary = None

            self.audit_log_repo.add(
                ClaimAuditLog(
                    claim_id=saved.id,
                    from_status=None,
                    to_status=ClaimStatus.SUBMITTED,
                    actor_id=SYSTEM_ACTOR_ID,
                    note="Claim submitted",
                )
            )
            self.audit_log_repo.add(
                ClaimAuditLog(
                    claim_id=saved.id,
                    from_status=ClaimStatus.SUBMITTED,
                    to_status=final_status,
                    actor_id=SYSTEM_ACTOR_ID,
                    note="Automatic audit decision",
                )
            )
            self.session.commit()
            self.session.refresh(saved)
        except HTTPException:
            self.session.rollback()
            raise
        except Exception as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return self._to_response(saved, stored_flags)

    def _summarize(self, claim: ExpenseClaim, flags: list[AuditFlag], score: int) -> str:
        try:
            summary = (self.summarizer.summarize(claim, flags, score) or "").strip()
            if summary:
                return summary
        except Exception:
            pass
        return TemplateSummarizer().summarize(claim, flags, score)

    def _to_response(
        self,
        claim: ExpenseClaim,
        flags: list[AuditFlag] | None = None,
    ) -> ClaimResponse:
        stored_flags = flags
        if stored_flags is None:
            stored_flags = self.audit_flag_repo.list_by_claim(claim.id)
        return ClaimResponse(
            id=claim.id,
            employee_id=claim.employee_id,
            merchant=claim.merchant,
            expense_date=claim.expense_date,
            amount=claim.amount,
            currency=claim.currency,
            category=claim.category,
            status=claim.status,
            risk_score=claim.risk_score,
            ai_summary=claim.ai_summary,
            receipt_path=claim.receipt_path,
            receipt_hash=claim.receipt_hash,
            flags=[
                ClaimFlagResponse(
                    rule_code=flag.rule_code,
                    severity=flag.severity,
                    message=flag.message,
                )
                for flag in stored_flags
            ],
            created_at=claim.created_at,
        )

    def _to_detail(self, claim: ExpenseClaim) -> ClaimDetailResponse:
        payload = self._to_response(claim)
        return ClaimDetailResponse(**payload.model_dump(), raw_text=claim.raw_text)

    def _delete_upload(self, receipt_path: str | None) -> None:
        if not receipt_path:
            return
        stored = resolve_upload_dir(get_settings().upload_dir) / Path(receipt_path).name
        if stored.exists():
            stored.unlink()
