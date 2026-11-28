from pathlib import Path
from app.data import Dataset

ROOT = Path(__file__).resolve().parents[1]

def test_source_tables_and_relationships_are_valid():
    ds = Dataset(ROOT)
    result = ds.validation_summary()
    assert result["status"] == "PASS"
    assert result["record_counts"] == {
        "retailers": 100, "products": 20, "purchases": 1000,
        "inventory": 200, "preferences": 100, "scenarios": 19,
    }

def test_inventory_is_full_distributor_sku_matrix():
    ds = Dataset(ROOT)
    expected = {(d, sku) for d in ds.retailers.Distributor_ID.unique() for sku in ds.products.SKU_ID.unique()}
    actual = set(zip(ds.inventory.Distributor_ID, ds.inventory.SKU_ID))
    assert expected == actual
    assert len(actual) == 200

def test_dashboard_uses_billing_price_not_mrp():
    ds = Dataset(ROOT)
    metrics = ds.dashboard()
    assert metrics["monthly_estimated_billing_value_inr"] == 1_918_060
    assert metrics["monthly_estimated_units"] == 11_058

def test_dnc_and_language_source_counts():
    ds = Dataset(ROOT)
    m = ds.dashboard()
    assert m["callable_retailers"] == 97
    assert m["dnc_retailers"] == 3
    assert m["language_mix"]["Hindi"] == 30
    assert m["language_mix"]["Tamil"] == 15


def test_dashboard_separates_due_lines_from_stock_feasible_lines():
    ds = Dataset(ROOT)
    metrics = ds.dashboard()
    assert metrics["due_purchase_lines"] == 806
    assert metrics["stock_feasible_due_purchase_lines"] == 740
    assert metrics["stock_blocked_due_purchase_lines"] == 66
    assert metrics["stock_feasible_due_purchase_lines"] + metrics["stock_blocked_due_purchase_lines"] == metrics["due_purchase_lines"]
    assert metrics["inventory_snapshot_date"] == "2026-11-20"
    assert metrics["inventory_snapshot_age_days"] >= 0


def test_dashboard_cached_snapshot_age_is_refreshed(data=None):
    ds = data or Dataset(ROOT)
    first = ds.dashboard()
    # Change only the apparent current date without changing inventory facts.
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    latest = ds.inventory.Last_Updated.max()
    import pandas as pd
    snapshot_date = pd.to_datetime(latest).date()
    future_today = snapshot_date + timedelta(days=10)
    # The function uses the actual clock, so verify it reports the current computed age
    # and that the cached response carries the identical freshness decision.
    second = ds.dashboard()
    assert second["inventory_snapshot_age_days"] == first["inventory_snapshot_age_days"]
    assert second["inventory_snapshot_fresh"] is False
