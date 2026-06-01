from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


FIXTURE = Path(__file__).parent / "fixtures" / "huawei_sample.csv"


def test_health_endpoint_reports_ready():
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_file_endpoint_runs_confirmed_payable_amount_flow():
    client = TestClient(app)

    response = client.post(
        "/analysis/file",
        json={"file_path": str(FIXTURE), "amount_field": "应付金额(¥)", "run_id": "run_api_test"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["run_id"] == "run_api_test"
    assert payload["validation"]["can_analyze"] is True
    assert payload["summary"]["total_amount"] == "185.01"
    assert payload["trend"]["can_calculate"] is False
    assert payload["report_context"]["facts"]["record_count"] == 4


def test_analyze_file_endpoint_requires_amount_confirmation_without_explicit_amount_field():
    client = TestClient(app)

    response = client.post("/analysis/file", json={"file_path": str(FIXTURE)})

    assert response.status_code == 409
    payload = response.json()
    assert payload["detail"]["needs_confirmation"] == ["actual_amount"]
    assert "应付金额(¥)" in payload["detail"]["candidates"]["actual_amount"]["alternatives"]
