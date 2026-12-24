from decimal import Decimal
from io import BytesIO, StringIO

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_report_aggregates import (
    _clear_claim_data,
    _insert_report_fixture,
    _require_postgres,
    _restore_claim_data,
    _snapshot_claim_data,
)


@pytest.fixture(scope="module")
def isolated_claim_tables():
    _require_postgres()
    snapshot = _snapshot_claim_data()
    _clear_claim_data()
    try:
        yield
    finally:
        _clear_claim_data()
        _restore_claim_data(snapshot)


@pytest.fixture
def client(isolated_claim_tables) -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def report_fixture(isolated_claim_tables):
    _clear_claim_data()
    _insert_report_fixture()
    try:
        yield
    finally:
        _clear_claim_data()


def _json_spend_totals(client: TestClient, month: str | None = None) -> list[Decimal]:
    params = {"viewer_id": 201}
    if month is not None:
        params["month"] = month
    response = client.get("/api/reports/monthly-spend", params=params)
    assert response.status_code == 200
    return [Decimal(row["total_amount"]) for row in response.json()["rows"]]


def test_csv_monthly_spend_totals_match_json(client: TestClient, report_fixture) -> None:
    json_totals = _json_spend_totals(client)
    response = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "csv"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="monthly-spend.csv"' in response.headers["content-disposition"]
    frame = pd.read_csv(StringIO(response.content.decode("utf-8")))
    csv_totals = [Decimal(str(value)) for value in frame["total_amount"].tolist()]
    assert csv_totals == json_totals
    assert list(frame.columns) == [
        "month",
        "department",
        "category",
        "total_amount",
        "claim_count",
    ]


def test_excel_monthly_spend_matches_csv(client: TestClient, report_fixture) -> None:
    csv_response = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "csv"},
    )
    excel_response = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "xlsx"},
    )
    assert csv_response.status_code == 200
    assert excel_response.status_code == 200
    assert 'filename="monthly-spend.xlsx"' in excel_response.headers["content-disposition"]
    csv_frame = pd.read_csv(StringIO(csv_response.content.decode("utf-8")))
    excel_frame = pd.read_excel(BytesIO(excel_response.content), sheet_name="spend")
    csv_totals = [Decimal(str(value)) for value in csv_frame["total_amount"].tolist()]
    excel_totals = [Decimal(str(value)) for value in excel_frame["total_amount"].tolist()]
    assert excel_totals == csv_totals
    assert excel_frame["claim_count"].tolist() == csv_frame["claim_count"].tolist()


def test_pdf_monthly_spend_downloads(client: TestClient, report_fixture) -> None:
    response = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "pdf"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert 'filename="monthly-spend.pdf"' in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF")


def test_top_flags_exports_download(client: TestClient, report_fixture) -> None:
    json_response = client.get("/api/reports/top-flags", params={"viewer_id": 201})
    assert json_response.status_code == 200
    payload = json_response.json()

    csv_response = client.get(
        "/api/reports/top-flags/export",
        params={"viewer_id": 201, "format": "csv"},
    )
    excel_response = client.get(
        "/api/reports/top-flags/export",
        params={"viewer_id": 201, "format": "xlsx"},
    )
    pdf_response = client.get(
        "/api/reports/top-flags/export",
        params={"viewer_id": 201, "format": "pdf"},
    )
    assert csv_response.status_code == 200
    assert excel_response.status_code == 200
    assert pdf_response.status_code == 200
    assert 'filename="top-flags.csv"' in csv_response.headers["content-disposition"]
    assert 'filename="top-flags.xlsx"' in excel_response.headers["content-disposition"]
    assert pdf_response.content.startswith(b"%PDF")

    csv_text = csv_response.content.decode("utf-8")
    assert "Top flagged employees" in csv_text
    assert "Most triggered rules" in csv_text
    assert "Turnaround" in csv_text
    assert str(payload["top_flagged_employees"][0]["flagged_claim_count"]) in csv_text

    workbook = pd.ExcelFile(BytesIO(excel_response.content))
    assert workbook.sheet_names == ["employees", "rules", "turnaround"]
    employees = pd.read_excel(workbook, sheet_name="employees")
    assert int(employees.iloc[0]["employee_id"]) == payload["top_flagged_employees"][0]["employee_id"]
    turnaround = pd.read_excel(workbook, sheet_name="turnaround")
    assert int(turnaround.iloc[0]["pending_review_count"]) == payload["pending_review_count"]


def test_month_filter_on_export_matches_json(client: TestClient, report_fixture) -> None:
    json_totals = _json_spend_totals(client, month="2026-12")
    response = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "csv", "month": "2026-12"},
    )
    assert response.status_code == 200
    frame = pd.read_csv(StringIO(response.content.decode("utf-8")))
    assert all(frame["month"] == "2026-12")
    csv_totals = [Decimal(str(value)) for value in frame["total_amount"].tolist()]
    assert csv_totals == json_totals


def test_empty_report_csv_still_has_header_row(
    client: TestClient, isolated_claim_tables
) -> None:
    _clear_claim_data()
    spend = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "csv"},
    )
    flags = client.get(
        "/api/reports/top-flags/export",
        params={"viewer_id": 201, "format": "csv"},
    )
    excel = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "xlsx"},
    )
    pdf = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "pdf"},
    )
    assert spend.status_code == 200
    header = spend.content.decode("utf-8").splitlines()[0]
    assert header == "month,department,category,total_amount,claim_count"
    assert flags.status_code == 200
    assert "employee_id,name,department,flagged_claim_count" in flags.content.decode("utf-8")
    excel_frame = pd.read_excel(BytesIO(excel.content), sheet_name="spend")
    assert list(excel_frame.columns) == [
        "month",
        "department",
        "category",
        "total_amount",
        "claim_count",
    ]
    assert excel_frame.empty
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


def test_employee_export_is_forbidden(client: TestClient, isolated_claim_tables) -> None:
    spend = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 102, "format": "csv"},
    )
    flags = client.get(
        "/api/reports/top-flags/export",
        params={"viewer_id": 102, "format": "pdf"},
    )
    assert spend.status_code == 403
    assert flags.status_code == 403


def test_unknown_format_returns_422(client: TestClient, isolated_claim_tables) -> None:
    xml_response = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "xml"},
    )
    excel_alias = client.get(
        "/api/reports/top-flags/export",
        params={"viewer_id": 201, "format": "excel"},
    )
    uppercase = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201, "format": "CSV"},
    )
    missing = client.get(
        "/api/reports/monthly-spend/export",
        params={"viewer_id": 201},
    )
    assert xml_response.status_code == 422
    assert excel_alias.status_code == 422
    assert uppercase.status_code == 422
    assert missing.status_code == 422
