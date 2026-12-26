from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError
from starlette.datastructures import UploadFile

from app.api.deps import get_expense_audit_service
from app.schemas.claims import ReceiptParseJson, ReceiptParseResponse
from app.services.expense_audit_service import ExpenseAuditService

router = APIRouter(prefix="/api/receipts", tags=["receipts"])


@router.post(
    "/parse",
    response_model=ReceiptParseResponse,
    responses={
        404: {"description": "Employee not found"},
        422: {"description": "Validation or file error"},
        500: {"description": "Database error"},
    },
)
async def parse_receipt(
    request: Request,
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> ReceiptParseResponse:
    content_type = (request.headers.get("content-type") or "").lower()

    if "application/json" in content_type:
        try:
            payload = ReceiptParseJson.model_validate(await request.json())
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid receipt payload",
            ) from exc
        return service.parse_from_text(payload.employee_id, payload.raw_text)

    if "multipart/form-data" in content_type:
        form = await request.form()
        raw_text = form.get("raw_text")
        receipt_file = form.get("receipt_file")
        employee_id_raw = form.get("employee_id")
        try:
            employee_id = int(str(employee_id_raw))
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="employee_id is required",
            ) from exc

        has_text = isinstance(raw_text, str) and raw_text.strip() != ""
        has_file = isinstance(receipt_file, UploadFile) and bool(receipt_file.filename)
        if has_text and has_file:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Send either raw_text or receipt_file, not both",
            )
        if has_text:
            return service.parse_from_text(employee_id, str(raw_text))
        if not has_file:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="receipt_file or raw_text is required",
            )
        return await service.parse_from_file(employee_id, receipt_file)

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Content-Type must be application/json or multipart/form-data",
    )
