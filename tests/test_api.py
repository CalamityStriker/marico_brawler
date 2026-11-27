from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_reports_loaded_dataset():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_data_quality_endpoint_exposes_source_discrepancies():
    response = client.get("/api/data-quality")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "PASS"
    assert body["record_counts"]["inventory"] == 200
    assert body["record_counts"]["scenarios"] == 19


def test_call_start_blocks_source_dnc():
    response = client.post("/api/calls", json={"retailer_id": "R001"})
    assert response.status_code == 409


def test_call_start_does_not_return_purchase_context_before_identity():
    response = client.post("/api/calls", json={"retailer_id": "R002"})
    assert response.status_code == 200
    assert "context" not in response.json()
