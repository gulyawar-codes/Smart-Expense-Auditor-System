from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.reports import MonthlySpendRow, TopFlaggedEmployee, TriggeredRule

SYSTEM_ACTOR_ID = 1


class ReportRepository:
    """Read-only aggregate queries for manager reports."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def monthly_spend(self, month: str | None) -> list[MonthlySpendRow]:
        stmt = text(
            """
            SELECT to_char(c.expense_date, 'YYYY-MM') AS month,
                   e.department,
                   c.category,
                   SUM(c.amount) AS total_amount,
                   COUNT(*) AS claim_count
            FROM expense_claims c
            JOIN employees e ON e.id = c.employee_id
            WHERE c.status IN ('AUTO_APPROVED', 'MANAGER_APPROVED')
              AND (CAST(:month AS text) IS NULL OR to_char(c.expense_date, 'YYYY-MM') = CAST(:month AS text))
            GROUP BY 1, 2, 3
            ORDER BY 1, 2, 3
            """
        )
        rows = self.session.execute(stmt, {"month": month}).mappings().all()
        return [
            MonthlySpendRow(
                month=str(row["month"]),
                department=str(row["department"]),
                category=str(row["category"]),
                total_amount=Decimal(str(row["total_amount"])),
                claim_count=int(row["claim_count"]),
            )
            for row in rows
        ]

    def top_flagged_employees(self, limit: int = 10) -> list[TopFlaggedEmployee]:
        stmt = text(
            """
            SELECT e.id, e.name, e.department, COUNT(*) AS flagged_claim_count
            FROM expense_claims c
            JOIN employees e ON e.id = c.employee_id
            WHERE c.risk_score > 0
              AND e.id <> :system_actor_id
            GROUP BY e.id, e.name, e.department
            ORDER BY flagged_claim_count DESC, e.id
            LIMIT :limit
            """
        )
        rows = self.session.execute(
            stmt,
            {"system_actor_id": SYSTEM_ACTOR_ID, "limit": limit},
        ).mappings().all()
        return [
            TopFlaggedEmployee(
                employee_id=int(row["id"]),
                name=str(row["name"]),
                department=str(row["department"]),
                flagged_claim_count=int(row["flagged_claim_count"]),
            )
            for row in rows
        ]

    def most_triggered_rules(self) -> list[TriggeredRule]:
        stmt = text(
            """
            SELECT rule_code, COUNT(*) AS trigger_count
            FROM audit_flags
            GROUP BY rule_code
            ORDER BY trigger_count DESC, rule_code
            """
        )
        rows = self.session.execute(stmt).mappings().all()
        return [
            TriggeredRule(
                rule_code=str(row["rule_code"]),
                trigger_count=int(row["trigger_count"]),
            )
            for row in rows
        ]

    def turnaround_stats(self) -> tuple[float | None, int, int]:
        stmt = text(
            """
            WITH flagged AS (
                SELECT claim_id, MIN(timestamp) AS flagged_at
                FROM claim_audit_log
                WHERE to_status = 'FLAGGED_FOR_AUDIT'
                GROUP BY claim_id
            ),
            decided AS (
                SELECT claim_id, MIN(timestamp) AS decided_at
                FROM claim_audit_log
                WHERE to_status IN ('MANAGER_APPROVED', 'REJECTED')
                GROUP BY claim_id
            )
            SELECT
                AVG(
                    EXTRACT(EPOCH FROM (d.decided_at - f.flagged_at)) / 3600.0
                ) AS average_turnaround_hours,
                COUNT(*) FILTER (WHERE d.claim_id IS NULL) AS pending_review_count,
                COUNT(*) FILTER (WHERE d.claim_id IS NOT NULL) AS decided_review_count
            FROM flagged f
            LEFT JOIN decided d ON d.claim_id = f.claim_id
            """
        )
        row = self.session.execute(stmt).mappings().one()
        average = row["average_turnaround_hours"]
        average_hours = None if average is None else round(float(average), 2)
        return (
            average_hours,
            int(row["pending_review_count"] or 0),
            int(row["decided_review_count"] or 0),
        )
