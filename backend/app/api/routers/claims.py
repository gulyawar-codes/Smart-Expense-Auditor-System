from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import ValidationError

from app.api.deps import get_expense_audit_service
from app.schemas.claims import (
    AuditLogEntryResponse,
    ClaimCreateHybrid,
    ClaimDetailResponse,
    ClaimResponse,
    ReviewRequest,
)
from app.services.expense_audit_service import ExpenseAuditService

router = APIRouter(prefix="/api/claims", tags=["claims"])

CLAIMS_OPENAPI_EXTRA = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": ClaimCreateHybrid.model_json_schema(),
                "example": {
                    "employee_id": 102,
                    "receipt_id": 41,
                    "merchant": "Uber",
                    "expense_date": "2026-12-05",
                    "amount": "1850.00",
                    "category": "CAB_FUEL",
                    "no_of_people": 1,
                    "description": "Airport drop",
                },
            }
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
        422: {"description": "Validation error"},
        500: {"description": "Database error"},
    },
)
async def submit_claim(
    request: Request,
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> ClaimResponse:
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" not in content_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Content-Type must be application/json",
        )
    try:
        payload = ClaimCreateHybrid.model_validate(await request.json())
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid claim payload",
        ) from exc
    return service.submit_hybrid(payload)


@router.get(
    "",
    response_model=list[ClaimResponse],
    responses={
        403: {"description": "Viewer is not allowed to list these claims"},
        404: {"description": "Viewer or employee not found"},
        422: {"description": "Missing viewer_id, missing filters, or unknown status"},
        500: {"description": "Database error"},
    },
)
def list_claims(
    viewer_id: int | None = Query(default=None),
    employee_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> list[ClaimResponse]:
    if viewer_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="viewer_id is required",
        )
    return service.list_claims(viewer_id, employee_id, status_filter)


@router.get(
    "/{claim_id}/audit-log",
    response_model=list[AuditLogEntryResponse],
    responses={
        403: {"description": "Viewer cannot read this claim history"},
        404: {"description": "Claim or viewer not found"},
        422: {"description": "Missing viewer_id"},
        500: {"description": "Database error"},
    },
)
def get_claim_audit_log(
    claim_id: int,
    viewer_id: int | None = Query(default=None),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> list[AuditLogEntryResponse]:
    if viewer_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="viewer_id is required",
        )
    return service.get_audit_log(claim_id, viewer_id)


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


@router.get(
    "/{claim_id}",
    response_model=ClaimDetailResponse,
    responses={
        403: {"description": "Viewer cannot read this claim"},
        404: {"description": "Claim or viewer not found"},
        422: {"description": "Missing viewer_id"},
        500: {"description": "Database error"},
    },
)
def get_claim(
    claim_id: int,
    viewer_id: int | None = Query(default=None),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> ClaimDetailResponse:
    if viewer_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="viewer_id is required",
        )
    return service.get_claim(claim_id, viewer_id)
