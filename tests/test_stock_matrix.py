"""Exhaustive inventory guard sweep across all 10 distributors × 20 SKUs."""
from pathlib import Path

import pytest

from app.data import Dataset
from app.engine import AgentEngine
from app.store import Store

ROOT = Path(__file__).resolve().parents[1]


def test_every_distributor_sku_pair_rejects_over_stock_and_caps_on_acceptance(tmp_path):
    data = Dataset(ROOT)
    store = Store(str(tmp_path / "stock-matrix.sqlite3"))
    agent = AgentEngine(data, store)
    checked = 0

    for distributor_id in sorted(data.retailers.Distributor_ID.unique()):
        candidates = data.retailers[data.retailers.Distributor_ID == distributor_id]
        retailer = None
        for row in candidates.to_dict("records"):
            pref = data.preference(row["Retailer_ID"]) or {}
            if str(pref.get("Do_Not_Call_Flag", "No")).strip().lower() not in {"yes", "true", "1"}:
                retailer = row
                break
        assert retailer is not None

        for product in data.products.to_dict("records"):
            sku = product["SKU_ID"]
            stock = data.stock(distributor_id, sku)
            available = int(stock["Available_Stock_Units"])
            started = agent.start_call(retailer["Retailer_ID"])
            call_id = started["call_id"]
            agent.respond(call_id, "Yes, this is the retailer")

            response = agent.respond(call_id, f"{sku} {available + 1} pieces")
            assert agent.sessions[call_id].items == {}, (distributor_id, sku, response)
            if available == 0:
                assert "out of stock" in response["message"].lower() or "उपलब्ध नहीं" in response["message"]
            else:
                assert agent.sessions[call_id].pending_available_qty == available
                agent.respond(call_id, "yes")
                assert agent.sessions[call_id].items == {sku: available}
                assert agent.sessions[call_id].items[sku] <= int(stock["Available_Stock_Units"])
            checked += 1

    assert checked == 200
    assert store.counts()["orders"] == 0  # stock acceptance is not order confirmation


def test_stock_snapshot_update_rejects_invalid_quantities_and_status():
    data = Dataset(ROOT)
    retailer = data.retailer("R002")
    distributor = retailer["Distributor_ID"]
    with pytest.raises(ValueError, match="nonnegative integer"):
        data.update_stock_snapshot(distributor, "P001", Available_Stock_Units=-1)
    with pytest.raises(ValueError, match="Zero stock"):
        data.update_stock_snapshot(distributor, "P001", Available_Stock_Units=0)
    with pytest.raises(ValueError, match="Positive stock"):
        data.update_stock_snapshot(distributor, "P001", Stock_Status="Out of stock")


def test_stock_snapshot_update_invalidates_context_call_plan_and_quality_caches():
    data = Dataset(ROOT)
    retailer = data.retailer("R002")
    distributor = retailer["Distributor_ID"]
    before = data.context("R002")
    before_signals = data.call_plan_signals()["R002"]["due_in_stock_sku_lines"]
    data.validation_summary()
    data.update_stock_snapshot(
        distributor, "P001", Available_Stock_Units=0,
        Stock_Status="Out of stock", Last_Updated="2026-11-28",
    )
    after = data.context("R002")
    after_signals = data.call_plan_signals()["R002"]["due_in_stock_sku_lines"]
    assert after["inventory_snapshot_date"] == "2026-11-28"
    assert after["inventory_snapshot_age_days"] == 0
    assert after["inventory_snapshot_fresh"] is True
    assert after_signals <= before_signals
    assert data.stock(distributor, "P001")["Available_Stock_Units"] == 0
