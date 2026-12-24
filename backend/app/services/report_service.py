import re

from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import not_found_exception
from app.domain.enums import Grade
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.report_repository import ReportRepository
from app.schemas.reports import MonthlySpendResponse, TopFlagsResponse

MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")


class ReportService:
    """Read-only manager reports. Never updates claims, flags, or audit rows."""

    def __init__(
        self,
        employee_repo: EmployeeRepository,
        report_repo: ReportRepository,
    ) -> None:
        self.employee_repo = employee_repo
        self.report_repo = report_repo

    def require_manager(self, viewer_id: int) -> Employee:
        try:
            viewer = self.employee_repo.get_by_id(viewer_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if viewer is None:
            raise not_found_exception("Viewer not found")
        if viewer.grade != Grade.MANAGER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a manager can view reports",
            )
        return viewer

    def monthly_spend(
        self,
        viewer_id: int,
        month: str | None = None,
    ) -> MonthlySpendResponse:
        self.require_manager(viewer_id)
        validated_month = self._validate_month(month)
        try:
            rows = self.report_repo.monthly_spend(validated_month)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return MonthlySpendResponse(rows=rows)

    def top_flags(self, viewer_id: int) -> TopFlagsResponse:
        self.require_manager(viewer_id)
        try:
            employees = self.report_repo.top_flagged_employees()
            rules = self.report_repo.most_triggered_rules()
            average_hours, pending_count, decided_count = (
                self.report_repo.turnaround_stats()
            )
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return TopFlagsResponse(
            top_flagged_employees=employees,
            most_triggered_rules=rules,
            average_turnaround_hours=average_hours,
            pending_review_count=pending_count,
            decided_review_count=decided_count,
        )

    def _validate_month(self, month: str | None) -> str | None:
        if month is None:
            return None
        cleaned = month.strip()
        if cleaned == "":
            return None
        if not MONTH_PATTERN.fullmatch(cleaned):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="month must be YYYY-MM",
            )
        year_text, month_text = cleaned.split("-")
        calendar_month = int(month_text)
        if calendar_month < 1 or calendar_month > 12:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="month must be a real calendar month",
            )
        if int(year_text) < 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="month must be a real calendar month",
            )
        return cleaned
