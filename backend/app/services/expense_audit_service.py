from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import not_found_exception
from app.domain.enums import ClaimStatus
from app.models.expense_claim import ExpenseClaim
from app.ocr.base import IOcrReader, ReceiptIngestError
from app.ocr.file_store import ingest_receipt_file, resolve_upload_dir
from app.parsers.base import IReceiptParser, ReceiptParseError
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.schemas.claims import ClaimResponse


class _MemoryUpload:
    def __init__(self, filename: str | None, content_type: str | None, data: bytes) -> None:
        self.filename = filename
        self.content_type = content_type
        self.data = data


class ExpenseAuditService:
    def __init__(
        self,
        session: Session,
        employee_repo: EmployeeRepository,
        expense_repo: ExpenseRepository,
        parser: IReceiptParser,
        ocr_reader: IOcrReader,
    ) -> None:
        self.session = session
        self.employee_repo = employee_repo
        self.expense_repo = expense_repo
        self.parser = parser
        self.ocr_reader = ocr_reader

    def submit_from_text(self, employee_id: int, raw_text: str) -> ClaimResponse:
        self._require_employee(employee_id)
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
        return self._save_claim(claim)

    async def submit_from_file(self, employee_id: int, upload: UploadFile) -> ClaimResponse:
        self._require_employee(employee_id)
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
            return self._save_claim(claim)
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

    def _require_employee(self, employee_id: int) -> None:
        try:
            employee = self.employee_repo.get_by_id(employee_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if employee is None:
            raise not_found_exception("Employee not found")

    def _parse_receipt(self, raw_text: str):
        try:
            return self.parser.parse(raw_text)
        except (ReceiptParseError, ValidationError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Receipt could not be parsed",
            ) from exc

    def _save_claim(self, claim: ExpenseClaim) -> ClaimResponse:
        try:
            saved = self.expense_repo.add(claim)
            self.session.commit()
            self.session.refresh(saved)
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return self._to_response(saved)

    def _to_response(self, claim: ExpenseClaim) -> ClaimResponse:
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
            flags=[],
            created_at=claim.created_at,
        )

    def _delete_upload(self, receipt_path: str | None) -> None:
        if not receipt_path:
            return
        stored = resolve_upload_dir("uploads") / Path(receipt_path).name
        if stored.exists():
            stored.unlink()
