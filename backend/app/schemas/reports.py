from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_serializer


class MonthlySpendRow(BaseModel):
    month: str
    department: str
    category: str
    total_amount: Decimal
    claim_count: int

    @field_serializer("total_amount")
    def serialize_amount(self, value: Decimal) -> str:
        return f"{Decimal(str(value)):.2f}"


class MonthlySpendResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "rows": [
                    {
                        "month": "2026-12",
                        "department": "Sales",
                        "category": "CAB_FUEL",
                        "total_amount": "1200.00",
                        "claim_count": 1,
                    }
                ]
            }
        }
    )

    rows: list[MonthlySpendRow]


class TopFlaggedEmployee(BaseModel):
    employee_id: int
    name: str
    department: str
    flagged_claim_count: int


class TriggeredRule(BaseModel):
    rule_code: str
    trigger_count: int


class TopFlagsResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "top_flagged_employees": [
                    {
                        "employee_id": 102,
                        "name": "Rahul Mehta",
                        "department": "Sales",
                        "flagged_claim_count": 2,
                    }
                ],
                "most_triggered_rules": [
                    {"rule_code": "SPLIT_TRANSACTION", "trigger_count": 1}
                ],
                "average_turnaround_hours": 1.25,
                "pending_review_count": 0,
                "decided_review_count": 1,
            }
        }
    )

    top_flagged_employees: list[TopFlaggedEmployee]
    most_triggered_rules: list[TriggeredRule]
    average_turnaround_hours: float | None
    pending_review_count: int
    decided_review_count: int
