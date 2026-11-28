from fastapi.testclient import TestClient

from app.main import app, data

client = TestClient(app)


def test_call_plan_uses_mapped_distributor_stock_and_is_simulation_only():
    response = client.get("/api/call-plan")
    assert response.status_code == 200
    body = response.json()
    assert body["live_dialing_enabled"] is False
    assert body["inventory_snapshot_date"] == "2026-11-20"
    assert body["inventory_snapshot_age_days"] >= 0
    assert len(body["items"]) == 100
    assert all(row["live_dialing_enabled"] is False for row in body["items"])


def test_call_plan_excludes_dnc_from_demo_eligibility_and_scores_in_stock_due_lines():
    body = client.get("/api/call-plan").json()
    dnc = [row for row in body["items"] if row["do_not_call"]]
    eligible = [row for row in body["items"] if row["eligible_for_demo_call"]]
    assert len(dnc) == 3
    assert len(eligible) == 97
    for row in body["items"]:
        assert row["demo_priority_score"] >= 0
        assert row["due_sku_lines"] >= row["due_in_stock_sku_lines"]
        assert row["due_sku_lines"] >= row["due_out_of_stock_sku_lines"]


def test_explainable_recommendations_respect_mapped_stock_and_report_reason():
    for retailer_id in data.retailers.Retailer_ID:
        context = data.context(retailer_id)
        distributor = context["retailer"]["Distributor_ID"]
        recs = context["recommendations"]
        scores = [float(row["Recommendation_Score"]) for row in recs]
        assert scores == sorted(scores, reverse=True)
        for row in recs:
            stock = data.stock(distributor, row["SKU_ID"])
            assert row["Available_Stock_Units"] == stock["Available_Stock_Units"]
            assert 1 <= row["Suggested_Units"] <= row["Available_Stock_Units"]
            assert row["Suggested_Units"] <= row["Uncapped_Suggested_Units"]
            assert row["Recommendation_Score"] >= 0
            assert "days since last order" in row["Reason"]


def test_recommendation_signal_coverage_and_stock_feasible_coverage_are_distinct():
    from app.data import Dataset
    from pathlib import Path

    ds = Dataset(Path(__file__).resolve().parents[1])
    merged = ds.purchases.merge(
        ds.preferences[["Retailer_ID", "Purchase_Frequency_Days"]], on="Retailer_ID"
    ).merge(ds.retailers[["Retailer_ID", "Distributor_ID"]], on="Retailer_ID").merge(
        ds.inventory, on=["Distributor_ID", "SKU_ID"]
    ).merge(ds.products[["SKU_ID", "MOQ_Units"]], on="SKU_ID")
    due = merged.Days_Since_Last_Order >= merged.Purchase_Frequency_Days * 0.8
    stock_feasible = merged.Available_Stock_Units >= merged.MOQ_Units
    assert int(due.sum()) == 806
    assert int((due & stock_feasible).sum()) == 740
    assert int((due & ~stock_feasible).sum()) == 66


def test_recommendations_are_moq_valid_stock_capped_and_score_explained():
    for retailer in data.all_retailers():
        context = data.context(retailer["Retailer_ID"])
        for rec in context["recommendations"]:
            product = data.product(rec["SKU_ID"])
            assert int(rec["Suggested_Units"]) >= int(product["MOQ_Units"])
            assert int(rec["Suggested_Units"]) <= int(rec["Available_Stock_Units"])
            assert 0 <= float(rec["Recommendation_Score"]) <= 100
            assert rec["Reason"]
