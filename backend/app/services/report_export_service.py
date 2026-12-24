from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO, StringIO

import pandas as pd
from fastapi import HTTPException, status
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.reports import MonthlySpendRow, TopFlagsResponse

ALLOWED_FORMATS = {"csv", "xlsx", "pdf"}
MONTHLY_SPEND_COLUMNS = [
    "month",
    "department",
    "category",
    "total_amount",
    "claim_count",
]
EMPLOYEE_COLUMNS = [
    "employee_id",
    "name",
    "department",
    "flagged_claim_count",
]
RULE_COLUMNS = ["rule_code", "trigger_count"]
TURNAROUND_COLUMNS = [
    "average_turnaround_hours",
    "pending_review_count",
    "decided_review_count",
]
MEDIA_TYPES = {
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


class ReportExportService:
    """Builds CSV, Excel, and PDF files from report payloads."""

    def export_monthly_spend(
        self,
        rows: list[MonthlySpendRow],
        export_format: str,
    ) -> tuple[bytes, str, str]:
        self._require_format(export_format)
        filename = f"monthly-spend.{export_format}"
        frame = self._monthly_spend_frame(rows)
        if export_format == "csv":
            return self._csv_bytes(frame), MEDIA_TYPES["csv"], filename
        if export_format == "xlsx":
            return self._excel_bytes({"spend": frame}), MEDIA_TYPES["xlsx"], filename
        return (
            self._monthly_spend_pdf(frame),
            MEDIA_TYPES["pdf"],
            filename,
        )

    def export_top_flags(
        self,
        payload: TopFlagsResponse,
        export_format: str,
    ) -> tuple[bytes, str, str]:
        self._require_format(export_format)
        filename = f"top-flags.{export_format}"
        employees = self._employees_frame(payload)
        rules = self._rules_frame(payload)
        turnaround = self._turnaround_frame(payload)
        if export_format == "csv":
            return (
                self._top_flags_csv(employees, rules, turnaround),
                MEDIA_TYPES["csv"],
                filename,
            )
        if export_format == "xlsx":
            return (
                self._excel_bytes(
                    {
                        "employees": employees,
                        "rules": rules,
                        "turnaround": turnaround,
                    }
                ),
                MEDIA_TYPES["xlsx"],
                filename,
            )
        return (
            self._top_flags_pdf(employees, rules, turnaround, payload),
            MEDIA_TYPES["pdf"],
            filename,
        )

    def _require_format(self, export_format: str) -> None:
        if export_format not in ALLOWED_FORMATS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="format must be csv, xlsx, or pdf",
            )

    def _monthly_spend_frame(self, rows: list[MonthlySpendRow]) -> pd.DataFrame:
        records = [
            {
                "month": row.month,
                "department": row.department,
                "category": row.category,
                "total_amount": f"{Decimal(str(row.total_amount)):.2f}",
                "claim_count": row.claim_count,
            }
            for row in rows
        ]
        return pd.DataFrame(records, columns=MONTHLY_SPEND_COLUMNS)

    def _employees_frame(self, payload: TopFlagsResponse) -> pd.DataFrame:
        records = [
            {
                "employee_id": row.employee_id,
                "name": row.name,
                "department": row.department,
                "flagged_claim_count": row.flagged_claim_count,
            }
            for row in payload.top_flagged_employees
        ]
        return pd.DataFrame(records, columns=EMPLOYEE_COLUMNS)

    def _rules_frame(self, payload: TopFlagsResponse) -> pd.DataFrame:
        records = [
            {
                "rule_code": row.rule_code,
                "trigger_count": row.trigger_count,
            }
            for row in payload.most_triggered_rules
        ]
        return pd.DataFrame(records, columns=RULE_COLUMNS)

    def _turnaround_frame(self, payload: TopFlagsResponse) -> pd.DataFrame:
        average = payload.average_turnaround_hours
        records = [
            {
                "average_turnaround_hours": "" if average is None else f"{average:.2f}",
                "pending_review_count": payload.pending_review_count,
                "decided_review_count": payload.decided_review_count,
            }
        ]
        return pd.DataFrame(records, columns=TURNAROUND_COLUMNS)

    def _csv_bytes(self, frame: pd.DataFrame) -> bytes:
        buffer = StringIO()
        frame.to_csv(buffer, index=False)
        return buffer.getvalue().encode("utf-8")

    def _top_flags_csv(
        self,
        employees: pd.DataFrame,
        rules: pd.DataFrame,
        turnaround: pd.DataFrame,
    ) -> bytes:
        sections = [
            self._csv_section("Top flagged employees", employees),
            self._csv_section("Most triggered rules", rules),
            self._csv_section("Turnaround", turnaround),
        ]
        return "\n".join(sections).encode("utf-8")

    def _csv_section(self, title: str, frame: pd.DataFrame) -> str:
        buffer = StringIO()
        buffer.write(f"{title}\n")
        frame.to_csv(buffer, index=False)
        return buffer.getvalue().rstrip("\n") + "\n"

    def _excel_bytes(self, sheets: dict[str, pd.DataFrame]) -> bytes:
        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            for sheet_name, frame in sheets.items():
                frame.to_excel(writer, sheet_name=sheet_name, index=False)
        return buffer.getvalue()

    def _monthly_spend_pdf(self, frame: pd.DataFrame) -> bytes:
        story = self._pdf_header("Monthly spend")
        if frame.empty:
            styles = getSampleStyleSheet()
            story.append(Paragraph("No approved spend rows", styles["Normal"]))
        else:
            story.append(self._pdf_table(frame))
        return self._build_pdf(story)

    def _top_flags_pdf(
        self,
        employees: pd.DataFrame,
        rules: pd.DataFrame,
        turnaround: pd.DataFrame,
        payload: TopFlagsResponse,
    ) -> bytes:
        styles = getSampleStyleSheet()
        story = self._pdf_header("Top flags")
        story.append(Paragraph("Top flagged employees", styles["Heading2"]))
        if employees.empty:
            story.append(Paragraph("No flagged employees", styles["Normal"]))
        else:
            story.append(self._pdf_table(employees))
        story.append(Spacer(1, 12))
        story.append(Paragraph("Most triggered rules", styles["Heading2"]))
        if rules.empty:
            story.append(Paragraph("No triggered rules", styles["Normal"]))
        else:
            story.append(self._pdf_table(rules))
        story.append(Spacer(1, 12))
        story.append(Paragraph("Turnaround", styles["Heading2"]))
        average = (
            "n/a"
            if payload.average_turnaround_hours is None
            else f"{payload.average_turnaround_hours:.2f}"
        )
        story.append(
            Paragraph(
                (
                    f"Average turnaround hours: {average}<br/>"
                    f"Pending review count: {payload.pending_review_count}<br/>"
                    f"Decided review count: {payload.decided_review_count}"
                ),
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 8))
        story.append(self._pdf_table(turnaround))
        return self._build_pdf(story)

    def _pdf_header(self, title: str) -> list:
        styles = getSampleStyleSheet()
        generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        return [
            Paragraph(title, styles["Title"]),
            Paragraph(f"Generated {generated}", styles["Normal"]),
            Spacer(1, 12),
        ]

    def _pdf_table(self, frame: pd.DataFrame) -> Table:
        data = [list(frame.columns)] + frame.astype(str).values.tolist()
        table = Table(data, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f9fafb")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return table

    def _build_pdf(self, story: list) -> bytes:
        buffer = BytesIO()
        document = SimpleDocTemplate(buffer, pagesize=A4)
        document.build(story)
        return buffer.getvalue()
