from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import ValidationError
from starlette.datastructures import UploadFile

from app.api.deps import get_expense_audit_service
from app.schemas.claims import ClaimCreateJson, ClaimResponse, ReviewRequest
from app.services.expense_audit_service import ExpenseAuditService

router = APIRouter(prefix="/api/claims", tags=["claims"])

CLAIMS_OPENAPI_EXTRA = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": ClaimCreateJson.model_json_schema(),
                "example": {
                    "employee_id": 102,
                    "raw_text": "UBER TRIP #9921 - 2026-12-05 - Total INR 1,850.00",
                },
            },
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["employee_id", "receipt_file"],
                    "properties": {
                        "employee_id": {"type": "integer", "example": 102},
                        "receipt_file": {"type": "string", "format": "binary"},
                    },
                }
            },
        },
    }
}


@router.post(
    "",
    response_model=ClaimResponse,
    status_code=status.HTTP_201_CREATED,
    openapi_extra=CLAIMS_OPENAPI_EXTRA,
    responses={
        404: {"description": "Employee not found"},
        422: {"description": "Validation, parse, or OCR error"},
        500: {"description": "Database error"},
    },
)
async def submit_claim(
    request: Request,
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> ClaimResponse:
    content_type = (request.headers.get("content-type") or "").lower()

    if "application/json" in content_type:
        try:
            payload = ClaimCreateJson.model_validate(await request.json())
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid claim payload",
            ) from exc
        return service.submit_from_text(payload.employee_id, payload.raw_text)

    if "multipart/form-data" in content_type:
        form = await request.form()
        raw_text = form.get("raw_text")
        receipt_file = form.get("receipt_file")
        employee_id_raw = form.get("employee_id")

        has_text = isinstance(raw_text, str) and raw_text.strip() != ""
        has_file = isinstance(receipt_file, UploadFile) and bool(receipt_file.filename)
        if has_text and has_file:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Send either raw_text or receipt_file, not both",
            )
        if not has_file:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="receipt_file is required",
            )
        try:
            employee_id = int(str(employee_id_raw))
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="employee_id is required",
            ) from exc
        return await service.submit_from_file(employee_id, receipt_file)

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Content-Type must be application/json or multipart/form-data",
    )


@router.get(
    "",
    response_model=list[ClaimResponse],
    responses={
        404: {"description": "Employee not found"},
        422: {"description": "Missing employee_id"},
        500: {"description": "Database error"},
    },
)
def list_claims(
    employee_id: int | None = Query(default=None),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> list[ClaimResponse]:
    if employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="employee_id is required",
        )
    return service.list_for_employee(employee_id)


@router.patch(
    "/{claim_id}/review",
    response_model=ClaimResponse,
    responses={
        403: {"description": "Actor is not a manager, is the system actor, or is reviewing own claim"},
        404: {"description": "Claim or manager not found"},
        409: {"description": "Claim is not awaiting review"},
        422: {"description": "Missing note, blank note, or invalid decision"},
        500: {"description": "Database error"},
    },
)
def review_claim(
    claim_id: int,
    payload: ReviewRequest,
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> ClaimResponse:
    return service.review_claim(claim_id, payload)
