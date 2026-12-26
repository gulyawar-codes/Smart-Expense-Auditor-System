from fastapi.testclient import TestClient

from tests.claim_dates import unique_weekday


def parse_receipt_text(client: TestClient, employee_id: int, raw_text: str):
    return client.post(
        "/api/receipts/parse",
        json={"employee_id": employee_id, "raw_text": raw_text},
    )


def submit_parsed_claim(
    client: TestClient,
    employee_id: int,
    raw_text: str,
    **overrides,
):
    parsed = parse_receipt_text(client, employee_id, raw_text)
    body = parsed.json() if parsed.headers.get("content-type", "").startswith("application/json") else {}
    extracted = body.get("extracted") or {}
    payload = {
        "employee_id": employee_id,
        "receipt_id": overrides.get("receipt_id", body.get("receipt_id")),
        "merchant": overrides.get("merchant", extracted.get("merchant") or "Unknown Merchant"),
        "expense_date": overrides.get(
            "expense_date",
            extracted.get("expense_date") or unique_weekday(),
        ),
        "amount": overrides.get("amount", extracted.get("amount") or "1.00"),
        "category": overrides.get("category", extracted.get("category") or "MISC"),
        "no_of_people": overrides.get("no_of_people", 1),
    }
    if "description" in overrides:
        payload["description"] = overrides["description"]
    return parsed, client.post("/api/claims", json=payload)


def submit_claim(client: TestClient, employee_id: int, raw_text: str, **overrides) -> dict:
    parsed, submitted = submit_parsed_claim(client, employee_id, raw_text, **overrides)
    assert parsed.status_code == 200
    assert submitted.status_code == 201
    return submitted.json()
