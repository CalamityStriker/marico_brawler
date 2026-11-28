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


def test_end_call_endpoint_discards_demo_draft():
    started = client.post("/api/calls", json={"retailer_id": "R002"})
    assert started.status_code == 200
    call_id = started.json()["call_id"]
    client.post(f"/api/calls/{call_id}/message", json={"message": "Yes, this is the retailer"})
    ended = client.post(f"/api/calls/{call_id}/end")
    assert ended.status_code == 200
    assert ended.json()["order_created"] is False
    assert ended.json()["state"]["active"] is False


def test_model_status_is_safe_and_deterministic_by_default():
    response = client.get("/api/model-status")
    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is False
    assert body["loaded"] is False
    assert body["model"] is None
    assert body["business_policy"] == "deterministic_authoritative"
    assert "api_key" not in body


def test_demo_call_contract_never_claims_live_dialing_or_live_oms():
    started = client.post("/api/calls", json={"retailer_id": "R002"})
    assert started.status_code == 200
    assert started.json()["simulation_only"] is True

    plan = client.get("/api/call-plan")
    assert plan.status_code == 200
    assert plan.json()["live_dialing_enabled"] is False
    assert all(item["live_dialing_enabled"] is False for item in plan.json()["items"])

    # No live dial/dispatch/OMS-write route is exposed by this prototype API.
    paths = set(client.get("/openapi.json").json()["paths"])
    assert not any("dial" in path.lower() or "dispatch" in path.lower() or "oms" in path.lower() for path in paths)
