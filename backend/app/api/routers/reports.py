from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response

from app.api.deps import get_report_export_service, get_report_service
from app.schemas.reports import MonthlySpendResponse, TopFlagsResponse
from app.services.report_export_service import ReportExportService
from app.services.report_service import ReportService

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _require_viewer_id(viewer_id: int | None) -> int:
    if viewer_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="viewer_id is required",
        )
    return viewer_id


def _require_format(export_format: str | None) -> str:
    if export_format is None or export_format.strip() == "":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="format is required",
        )
    return export_format


def _download_response(content: bytes, media_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/monthly-spend",
    response_model=MonthlySpendResponse,
    responses={
        403: {"description": "Viewer is not a manager"},
        404: {"description": "Viewer not found"},
        422: {"description": "Missing viewer_id or invalid month"},
        500: {"description": "Database error"},
    },
)
def get_monthly_spend(
    viewer_id: int | None = Query(default=None),
    month: str | None = Query(default=None),
    service: ReportService = Depends(get_report_service),
) -> MonthlySpendResponse:
    return service.monthly_spend(_require_viewer_id(viewer_id), month)


@router.get(
    "/top-flags",
    response_model=TopFlagsResponse,
    responses={
        403: {"description": "Viewer is not a manager"},
        404: {"description": "Viewer not found"},
        422: {"description": "Missing viewer_id"},
        500: {"description": "Database error"},
    },
)
def get_top_flags(
    viewer_id: int | None = Query(default=None),
    service: ReportService = Depends(get_report_service),
) -> TopFlagsResponse:
    return service.top_flags(_require_viewer_id(viewer_id))


@router.get(
    "/monthly-spend/export",
    responses={
        403: {"description": "Viewer is not a manager"},
        404: {"description": "Viewer not found"},
        422: {"description": "Missing viewer_id, missing format, invalid format, or invalid month"},
        500: {"description": "Database error"},
    },
)
def export_monthly_spend(
    viewer_id: int | None = Query(default=None),
    format: str | None = Query(default=None),
    month: str | None = Query(default=None),
    service: ReportService = Depends(get_report_service),
    export_service: ReportExportService = Depends(get_report_export_service),
) -> Response:
    payload = service.monthly_spend(_require_viewer_id(viewer_id), month)
    content, media_type, filename = export_service.export_monthly_spend(
        payload.rows,
        _require_format(format),
    )
    return _download_response(content, media_type, filename)


@router.get(
    "/top-flags/export",
    responses={
        403: {"description": "Viewer is not a manager"},
        404: {"description": "Viewer not found"},
        422: {"description": "Missing viewer_id, missing format, or invalid format"},
        500: {"description": "Database error"},
    },
)
def export_top_flags(
    viewer_id: int | None = Query(default=None),
    format: str | None = Query(default=None),
    service: ReportService = Depends(get_report_service),
    export_service: ReportExportService = Depends(get_report_export_service),
) -> Response:
    payload = service.top_flags(_require_viewer_id(viewer_id))
    content, media_type, filename = export_service.export_top_flags(
        payload,
        _require_format(format),
    )
    return _download_response(content, media_type, filename)
