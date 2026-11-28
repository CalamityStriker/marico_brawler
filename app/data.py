from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Any
import pandas as pd

FILES = {
    "retailers": "Marico_Synthetic_Data_Final_Excel_Data.xlsx - Retailer_Master.csv",
    "products": "Marico_Synthetic_Data_Final_Excel_Data.xlsx - Product_Master.csv",
    "purchases": "Marico_Synthetic_Data_Final_Excel_Data.xlsx - Purchase_History.csv",
    "inventory": "Marico_Synthetic_Data_Final_Excel_Data.xlsx - Distributor_Inventory.csv",
    "preferences": "Marico_Synthetic_Data_Final_Excel_Data.xlsx - Retailer_Preferences.csv",
    "scenarios": "Marico_Synthetic_Data_Final_Excel_Data.xlsx - Call_Scenarios.csv",
}

REQUIRED = {
    "retailers": {"Retailer_ID", "Retailer_Name", "City", "State", "Preferred_Language", "Outlet_Type", "Retailer_Segment", "Distributor_ID", "Synthetic_Contact_ID", "Estimated_Monthly_Sales_INR"},
    "products": {"SKU_ID", "Brand", "Product_Name", "Pack_Size", "Category", "MRP_INR", "Distributor_Billing_Price_INR", "Selling_Unit", "MOQ_Units"},
    "purchases": {"Transaction_ID", "Retailer_ID", "SKU_ID", "Order_Date", "Last_Order_Quantity_Units", "Previous_Order_Quantity_Units", "Average_Monthly_Quantity_Units", "Days_Since_Last_Order"},
    "inventory": {"Distributor_ID", "SKU_ID", "Available_Stock_Units", "Stock_Status", "Last_Updated"},
    "preferences": {"Retailer_ID", "Preferred_Calling_Window", "Preferred_Language", "Preferred_Brands", "Purchase_Frequency_Days", "Typical_Order_Value_INR", "Cross_Sell_Opportunity", "Do_Not_Call_Flag"},
    "scenarios": {"Scenario_ID", "Scenario_Name", "Retailer_Statement_or_Setup", "Expected_Agent_Behaviour", "Pass_Criteria"},
}

@dataclass
class DataQualityError(Exception):
    issues: list[str]
    def __str__(self) -> str:
        return "; ".join(self.issues)

class Dataset:
    def __init__(self, root: Path | str):
        self.root = Path(root)
        docs = self.root / "docs"
        self.tables: dict[str, pd.DataFrame] = {}
        for key, filename in FILES.items():
            path = docs / filename
            if not path.exists():
                # Support running from a package root with canonical short files.
                short = self.root / "data" / f"{key}.csv"
                if short.exists():
                    path = short
                else:
                    raise FileNotFoundError(f"Required source table missing: {path}")
            self.tables[key] = pd.read_csv(path, keep_default_na=False)
        self._cast_numeric()
        self.validate()
        self.retailers = self.tables["retailers"]
        self.products = self.tables["products"]
        self.purchases = self.tables["purchases"]
        self.inventory = self.tables["inventory"]
        self.preferences = self.tables["preferences"]
        self.scenarios = self.tables["scenarios"]
        self._retailer = self.retailers.set_index("Retailer_ID", drop=False).to_dict("index")
        self._product = self.products.set_index("SKU_ID", drop=False).to_dict("index")
        self._preference = self.preferences.set_index("Retailer_ID", drop=False).to_dict("index")
        self._purchases_by_retailer = {
            str(retailer_id): frame.copy()
            for retailer_id, frame in self.purchases.groupby("Retailer_ID", sort=False)
        }
        self._context_cache: dict[str, dict[str, Any]] = {}
        self._call_plan_signals_cache: dict[str, dict[str, int]] | None = None
        self._dashboard_cache: dict[str, Any] | None = None
        self.refresh_inventory_index()

    def _cast_numeric(self) -> None:
        numeric = {
            "retailers": ["Estimated_Monthly_Sales_INR"],
            "products": ["MRP_INR", "Distributor_Billing_Price_INR", "MOQ_Units"],
            "purchases": ["Last_Order_Quantity_Units", "Previous_Order_Quantity_Units", "Average_Monthly_Quantity_Units", "Days_Since_Last_Order"],
            "inventory": ["Available_Stock_Units"],
            "preferences": ["Purchase_Frequency_Days", "Typical_Order_Value_INR"],
        }
        for table, cols in numeric.items():
            for col in cols:
                self.tables[table][col] = pd.to_numeric(self.tables[table][col], errors="raise")

    def validate(self) -> list[str]:
        issues: list[str] = []
        for name, required in REQUIRED.items():
            frame = self.tables[name]
            missing_cols = required - set(frame.columns)
            if missing_cols:
                issues.append(f"{name}: missing columns {sorted(missing_cols)}")
                continue
            if frame[list(required)].isna().any().any() or (frame[list(required)].astype(str).apply(lambda s: s.str.strip().eq("")).any().any()):
                issues.append(f"{name}: blank required values")
        if issues:
            raise DataQualityError(issues)
        unique_checks = [
            ("retailers", "Retailer_ID"),
            ("products", "SKU_ID"),
            ("preferences", "Retailer_ID"),
            ("inventory", ["Distributor_ID", "SKU_ID"]),
            ("purchases", "Transaction_ID"),
            ("purchases", ["Retailer_ID", "SKU_ID"]),
            ("scenarios", "Scenario_ID"),
        ]
        for table, key in unique_checks:
            if self.tables[table].duplicated(key).any():
                issues.append(f"{table}: duplicate key {key}")
        r, p, h, inv, pref = (self.tables[k] for k in ("retailers", "products", "purchases", "inventory", "preferences"))
        retailer_ids, sku_ids = set(r.Retailer_ID), set(p.SKU_ID)
        if not set(h.Retailer_ID).issubset(retailer_ids): issues.append("purchases: unknown Retailer_ID")
        if not set(h.SKU_ID).issubset(sku_ids): issues.append("purchases: unknown SKU_ID")
        if not set(pref.Retailer_ID).issubset(retailer_ids): issues.append("preferences: unknown Retailer_ID")
        if set(pref.Retailer_ID) != retailer_ids: issues.append("preferences: every retailer must have exactly one preference row")
        if not set(inv.SKU_ID).issubset(sku_ids): issues.append("inventory: unknown SKU_ID")
        if not set(r.Distributor_ID).issubset(set(inv.Distributor_ID)): issues.append("inventory: missing retailer distributor mapping")
        expected = {(d, s) for d in r.Distributor_ID.unique() for s in p.SKU_ID.unique()}
        actual = set(zip(inv.Distributor_ID, inv.SKU_ID))
        if expected != actual:
            issues.append(f"inventory: distributor-SKU coverage mismatch ({len(expected - actual)} missing, {len(actual - expected)} extra)")
        nonnegative = {
            "retailers": ["Estimated_Monthly_Sales_INR"],
            "products": ["MRP_INR", "Distributor_Billing_Price_INR"],
            "purchases": ["Last_Order_Quantity_Units", "Previous_Order_Quantity_Units", "Average_Monthly_Quantity_Units", "Days_Since_Last_Order"],
            "inventory": ["Available_Stock_Units"],
        }
        for table, columns in nonnegative.items():
            for column in columns:
                if (self.tables[table][column] < 0).any():
                    issues.append(f"{table}: negative values in {column}")
        if (h[["Last_Order_Quantity_Units", "Previous_Order_Quantity_Units", "Average_Monthly_Quantity_Units"]] <= 0).any().any():
            issues.append("purchases: order quantities and monthly average must be positive")
        if (pref.Purchase_Frequency_Days <= 0).any():
            issues.append("preferences: Purchase_Frequency_Days must be positive")
        if (p.MOQ_Units <= 0).any():
            issues.append("products: MOQ_Units must be positive")
        if (p.MRP_INR <= 0).any() or (p.Distributor_Billing_Price_INR <= 0).any():
            issues.append("products: MRP and billing price must be positive")
        if (p.Distributor_Billing_Price_INR > p.MRP_INR).any(): issues.append("products: billing price exceeds MRP")
        try:
            pd.to_datetime(h.Order_Date, errors="raise")
        except Exception:
            issues.append("purchases: invalid Order_Date")
        try:
            pd.to_datetime(inv.Last_Updated, errors="raise")
        except Exception:
            issues.append("inventory: invalid Last_Updated")
        if set(inv.loc[inv.Available_Stock_Units.eq(0), "Stock_Status"]) - {"Out of stock"}:
            issues.append("inventory: zero-stock row is not labelled Out of stock")
        if set(inv.loc[inv.Available_Stock_Units.gt(0), "Stock_Status"]) & {"Out of stock"}:
            issues.append("inventory: positive-stock row is labelled Out of stock")
        if issues:
            raise DataQualityError(issues)
        return ["Required columns and values present", "Primary keys unique", "Retailer/product foreign keys valid", "Full retailer-distributor-SKU inventory matrix present", "Stock and pricing constraints valid"]

    def retailer(self, retailer_id: str) -> dict[str, Any] | None:
        return self._retailer.get(retailer_id)

    def product(self, sku_id: str) -> dict[str, Any] | None:
        return self._product.get(sku_id)

    def preference(self, retailer_id: str) -> dict[str, Any] | None:
        return self._preference.get(retailer_id)

    def refresh_inventory_index(self) -> None:
        """Rebuild constant-time stock lookup and invalidate inventory-dependent caches."""
        self._stock_by_pair = {
            (str(row["Distributor_ID"]), str(row["SKU_ID"])): row
            for row in self.inventory.to_dict("records")
        }
        self._context_cache.clear()
        self._call_plan_signals_cache = None
        self._dashboard_cache = None
        self._validation_summary_cache = None

    def update_stock_snapshot(self, distributor_id: str, sku_id: str, **changes: Any) -> None:
        """Update one synthetic inventory row and refresh all dependent indexes."""
        valid = {"Available_Stock_Units", "Stock_Status", "Last_Updated"}
        if not changes or set(changes) - valid:
            raise ValueError("Only stock quantity, status and snapshot date may be updated")
        mask = (self.inventory.Distributor_ID == distributor_id) & (self.inventory.SKU_ID == sku_id)
        if int(mask.sum()) != 1:
            raise KeyError((distributor_id, sku_id))
        row = self.inventory.loc[mask].iloc[0].to_dict()
        candidate = {**row, **changes}
        try:
            quantity = float(candidate["Available_Stock_Units"])
            if not quantity.is_integer() or quantity < 0:
                raise ValueError("Available_Stock_Units must be a nonnegative integer")
            pd.to_datetime(candidate["Last_Updated"], errors="raise")
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Invalid inventory snapshot update: {exc}") from exc
        if quantity == 0 and candidate["Stock_Status"] != "Out of stock":
            raise ValueError("Zero stock must be labelled Out of stock")
        if quantity > 0 and candidate["Stock_Status"] == "Out of stock":
            raise ValueError("Positive stock cannot be labelled Out of stock")
        for key, value in candidate.items():
            self.inventory.loc[mask, key] = value
        self._stock_by_pair[(distributor_id, sku_id)] = candidate
        self._context_cache.clear()
        self._call_plan_signals_cache = None
        self._dashboard_cache = None
        self._validation_summary_cache = None

    def stock(self, distributor_id: str, sku_id: str) -> dict[str, Any] | None:
        row = self._stock_by_pair.get((str(distributor_id), str(sku_id)))
        return dict(row) if row is not None else None

    def call_plan_signals(self) -> dict[str, dict[str, int]]:
        """Precompute due and stock-feasible SKU line counts per retailer."""
        if self._call_plan_signals_cache is None:
            due = self.purchases.merge(
                self.preferences[["Retailer_ID", "Purchase_Frequency_Days"]], on="Retailer_ID"
            ).merge(self.retailers[["Retailer_ID", "Distributor_ID"]], on="Retailer_ID")
            due = due.merge(
                self.inventory[["Distributor_ID", "SKU_ID", "Available_Stock_Units"]],
                on=["Distributor_ID", "SKU_ID"], how="left",
            ).merge(self.products[["SKU_ID", "MOQ_Units"]], on="SKU_ID", how="left")
            due["is_due"] = due.Days_Since_Last_Order >= due.Purchase_Frequency_Days * 0.8
            due["stock_feasible"] = due.Available_Stock_Units >= due.MOQ_Units
            due["due_in_stock"] = due.is_due & due.stock_feasible
            due["due_out_of_stock"] = due.is_due & ~due.stock_feasible
            grouped = due.groupby("Retailer_ID").agg(
                due_sku_lines=("is_due", "sum"),
                due_in_stock_sku_lines=("due_in_stock", "sum"),
                due_out_of_stock_sku_lines=("due_out_of_stock", "sum"),
            )
            self._call_plan_signals_cache = {
                str(rid): {key: int(value) for key, value in row.items()}
                for rid, row in grouped.to_dict("index").items()
            }
        return self._call_plan_signals_cache

    def all_retailers(self, query: str = "") -> list[dict[str, Any]]:
        frame = self.retailers
        if query.strip():
            q = query.strip().casefold()
            mask = frame.apply(lambda row: any(q in str(value).casefold() for value in [row.Retailer_ID, row.Retailer_Name, row.City, row.State, row.Distributor_ID]), axis=1)
            frame = frame[mask]
        return frame.sort_values("Retailer_ID").to_dict("records")

    def inventory_for(self, distributor_id: str) -> pd.DataFrame:
        return self.inventory[self.inventory.Distributor_ID == distributor_id].merge(self.products, on="SKU_ID", how="left")

    def context(self, retailer_id: str) -> dict[str, Any]:
        retailer = self.retailer(retailer_id)
        if retailer is None:
            raise KeyError(retailer_id)
        cached = self._context_cache.get(retailer_id)
        if cached is not None:
            result = deepcopy(cached)
            snapshot = pd.to_datetime(self.inventory.Last_Updated, errors="coerce").max()
            snapshot_date = snapshot.date() if pd.notna(snapshot) else None
            today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()
            age = (today_ist - snapshot_date).days if snapshot_date else None
            result["inventory_snapshot_date"] = str(snapshot_date) if snapshot_date else None
            result["inventory_snapshot_age_days"] = age
            result["inventory_snapshot_fresh"] = age is not None and 0 <= age <= 3
            return result
        pref = self.preference(retailer_id) or {}
        retailer_history = self._purchases_by_retailer.get(retailer_id, self.purchases.iloc[0:0])
        history = retailer_history.merge(self.products, on="SKU_ID", how="left")
        history = history.merge(self.inventory[self.inventory.Distributor_ID == retailer["Distributor_ID"]], on=["SKU_ID"], how="left")
        cycle_days = int(pref.get("Purchase_Frequency_Days", 30))
        history["Purchase_Frequency_Days"] = cycle_days
        history["Due_Ratio"] = history.Days_Since_Last_Order / max(cycle_days, 1)
        history["Is_Due"] = history.Due_Ratio >= 0.8
        # One-cycle demand estimate from the supplied monthly average. It is a
        # transparent heuristic, not a learned demand forecast.
        history["Uncapped_Suggested_Units"] = (
            history.Average_Monthly_Quantity_Units.mul(cycle_days / 30).round().clip(lower=1).astype(int)
        )
        # A suggestion must satisfy the catalogue MOQ as well as distributor
        # availability; otherwise the recommender would offer an unorderable qty.
        history["Demand_With_MOQ_Units"] = history[["Uncapped_Suggested_Units", "MOQ_Units"]].max(axis=1).astype(int)
        history["Suggested_Units"] = history[["Demand_With_MOQ_Units", "Available_Stock_Units"]].min(axis=1).astype(int)
        history["Stock_Coverage"] = (
            history.Available_Stock_Units / history.Uncapped_Suggested_Units.clip(lower=1)
        ).clip(upper=1.0)
        preferred_brands = {x.strip().casefold() for x in str(pref.get("Preferred_Brands", "")).split(",") if x.strip()}
        history["Preferred_Brand_Match"] = history.Brand.astype(str).str.casefold().isin(preferred_brands)
        history["Recent_Order_Stability"] = (
            1 - (history.Last_Order_Quantity_Units - history.Previous_Order_Quantity_Units).abs()
            / history[["Last_Order_Quantity_Units", "Previous_Order_Quantity_Units"]].max(axis=1).clip(lower=1)
        ).clip(lower=0, upper=1)
        # Explainable next-best-action score: urgency 45%, brand affinity 20%,
        # repeatability 15%, and stock coverage 20%. No target labels are
        # available for a defensible supervised training set.
        urgency = ((history.Due_Ratio - 0.8) / 1.2).clip(lower=0, upper=1)
        history["Recommendation_Score"] = (
            100 * (0.45 * urgency
                  + 0.20 * history.Preferred_Brand_Match.astype(float)
                  + 0.15 * history.Recent_Order_Stability
                  + 0.20 * history.Stock_Coverage)
        ).round(1)
        recs = history[history.Is_Due & (history.Available_Stock_Units >= history.MOQ_Units)].copy()
        recs["Reason"] = recs.apply(
            lambda x: (
                f"{int(x.Days_Since_Last_Order)} days since last order "
                f"({x.Due_Ratio:.1f}× the {cycle_days}-day cycle); "
                f"{int(x.Available_Stock_Units)} units at mapped distributor; "
                f"suggestion capped to {int(x.Suggested_Units)} units"
            ),
            axis=1,
        )
        recs = recs.sort_values(
            ["Recommendation_Score", "Days_Since_Last_Order", "SKU_ID"],
            ascending=[False, False, True],
        )
        snapshot = pd.to_datetime(self.inventory.Last_Updated, errors="coerce").max()
        snapshot_date = snapshot.date() if pd.notna(snapshot) else None
        today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        snapshot_age_days = (today_ist - snapshot_date).days if snapshot_date else None
        result = {
            "retailer": retailer,
            "preferences": pref,
            "purchase_history": history.sort_values("Days_Since_Last_Order", ascending=False).to_dict("records"),
            "recommendations": recs.head(6).to_dict("records"),
            "cross_sell": self.cross_sell(retailer_id),
            "inventory_snapshot_date": str(snapshot_date) if snapshot_date else None,
            "inventory_snapshot_age_days": snapshot_age_days,
            "inventory_snapshot_fresh": snapshot_age_days is not None and 0 <= snapshot_age_days <= 3,
            "recommendation_method": "explainable_v1",
        }
        self._context_cache[retailer_id] = deepcopy(result)
        return deepcopy(result)

    def cross_sell(self, retailer_id: str) -> list[dict[str, Any]]:
        pref = self.preference(retailer_id) or {}
        retailer = self.retailer(retailer_id) or {}
        raw = str(pref.get("Cross_Sell_Opportunity", ""))
        history = self.purchases[self.purchases.Retailer_ID == retailer_id]
        candidate_ids: list[str] = []
        low = raw.casefold()
        if "saffola gold" in low:
            prior = history[history.SKU_ID.isin(["P006", "P007"])].sort_values("Days_Since_Last_Order", ascending=False)
            candidate_ids = [str(prior.iloc[0].SKU_ID)] if len(prior) else ["P006"]
        elif "parachute 200" in low:
            candidate_ids = ["P001"]
        elif "livon" in low or "set wet" in low:
            last = history[history.SKU_ID.isin(["P012", "P013", "P014", "P015"])].sort_values("Days_Since_Last_Order", ascending=False)
            if len(last):
                candidate_ids = ["P014" if str(last.iloc[0].SKU_ID) in {"P012", "P013"} else "P012"]
            else:
                candidate_ids = ["P012", "P014"]
        elif "saffola oats" in low:
            last = history[history.SKU_ID.isin(["P009", "P010", "P011"])].sort_values("Days_Since_Last_Order", ascending=False)
            candidate_ids = [str(last.iloc[0].SKU_ID)] if len(last) else ["P009"]
        result = []
        for sku in candidate_ids:
            product = self.product(sku)
            stock = self.stock(str(retailer.get("Distributor_ID", "")), sku)
            if product and stock and int(stock["Available_Stock_Units"]) >= int(product["MOQ_Units"]):
                snapshot = pd.to_datetime(stock.get("Last_Updated"), errors="coerce")
                snapshot_date = snapshot.date() if pd.notna(snapshot) else None
                age_days = (datetime.now(ZoneInfo("Asia/Kolkata")).date() - snapshot_date).days if snapshot_date else None
                result.append({
                    **product,
                    "Available_Stock_Units": int(stock["Available_Stock_Units"]),
                    "Stock_Status": stock.get("Stock_Status", "Unknown"),
                    "Last_Updated": str(snapshot_date) if snapshot_date else None,
                    "Inventory_Snapshot_Age_Days": age_days,
                    "Inventory_Snapshot_Fresh": age_days is not None and 0 <= age_days <= 3,
                    "Reason": raw,
                })
        return result[:1]

    def dashboard(self) -> dict[str, Any]:
        if self._dashboard_cache is not None:
            cached = deepcopy(self._dashboard_cache)
            latest = pd.to_datetime(self.inventory.Last_Updated, errors="coerce").max()
            snapshot_date = latest.date() if pd.notna(latest) else None
            age = (datetime.now(ZoneInfo("Asia/Kolkata")).date() - snapshot_date).days if snapshot_date else None
            cached["inventory_snapshot_date"] = str(snapshot_date) if snapshot_date else None
            cached["inventory_snapshot_age_days"] = age
            cached["inventory_snapshot_fresh"] = age is not None and 0 <= age <= 3
            return cached
        r, p, h, inv, pref = self.retailers, self.products, self.purchases, self.inventory, self.preferences
        enriched = h.merge(p[["SKU_ID", "Brand", "Product_Name", "Distributor_Billing_Price_INR"]], on="SKU_ID")
        enriched["Estimated_Monthly_Billing_Value_INR"] = enriched.Average_Monthly_Quantity_Units * enriched.Distributor_Billing_Price_INR
        due = h.merge(pref[["Retailer_ID", "Purchase_Frequency_Days"]], on="Retailer_ID")
        due["Is_Due"] = due.Days_Since_Last_Order >= due.Purchase_Frequency_Days * 0.8
        signals = self.call_plan_signals()
        due_stock_feasible = sum(row["due_in_stock_sku_lines"] for row in signals.values())
        due_stock_blocked = sum(row["due_out_of_stock_sku_lines"] for row in signals.values())
        brand = enriched.groupby("Brand").Estimated_Monthly_Billing_Value_INR.sum().sort_values(ascending=False)
        top_sku = enriched.groupby(["SKU_ID", "Product_Name"]).Estimated_Monthly_Billing_Value_INR.sum().sort_values(ascending=False).head(5)
        updated = pd.to_datetime(inv.Last_Updated, errors="coerce").max()
        age = (datetime.now(ZoneInfo("Asia/Kolkata")).date() - updated.date()).days if pd.notna(updated) else None
        dnc = pref.Do_Not_Call_Flag.astype(str).str.strip().str.lower().isin(["yes", "true", "1"])
        result = {
            "retailers": int(len(r)), "products": int(len(p)), "purchase_records": int(len(h)),
            "distributors": int(inv.Distributor_ID.nunique()), "inventory_rows": int(len(inv)),
            "scenario_records": int(len(self.scenarios)), "dnc_retailers": int(dnc.sum()),
            "callable_retailers": int(len(r) - dnc.sum()),
            "inventory_out_of_stock": int((inv.Available_Stock_Units == 0).sum()),
            "inventory_low_stock": int((inv.Stock_Status == "Low stock").sum()),
            "inventory_available": int((inv.Stock_Status == "Available").sum()),
            "inventory_snapshot_date": str(updated.date()) if pd.notna(updated) else None,
            "inventory_snapshot_age_days": age,
            "inventory_snapshot_fresh": age is not None and 0 <= age <= 3,
            "recommendation_method": "explainable_v1",
            "monthly_estimated_units": int(h.Average_Monthly_Quantity_Units.sum()),
            "monthly_estimated_billing_value_inr": int(enriched.Estimated_Monthly_Billing_Value_INR.sum()),
            "average_estimated_monthly_billing_value_per_retailer_inr": round(float(enriched.groupby("Retailer_ID").Estimated_Monthly_Billing_Value_INR.sum().mean()), 2),
            "due_purchase_lines": int(due.Is_Due.sum()), "due_purchase_lines_pct": round(float(due.Is_Due.mean() * 100), 1),
            "stock_feasible_due_purchase_lines": int(due_stock_feasible),
            "stock_blocked_due_purchase_lines": int(due_stock_blocked),
            "stock_feasible_due_purchase_lines_pct": round(100 * due_stock_feasible / max(1, int(due.Is_Due.sum())), 1),
            "retailers_with_due_lines": int(due.groupby("Retailer_ID").Is_Due.any().sum()),
            "language_mix": r.Preferred_Language.value_counts().to_dict(),
            "brand_estimated_monthly_value_inr": {str(k): int(v) for k, v in brand.items()},
            "top_skus_estimated_monthly_value_inr": [{"sku_id": str(idx[0]), "product_name": str(idx[1]), "value_inr": int(val)} for idx, val in top_sku.items()],
        }
        self._dashboard_cache = deepcopy(result)
        return deepcopy(result)

    def validation_summary(self) -> dict[str, Any]:
        cached = getattr(self, "_validation_summary_cache", None)
        if cached is not None:
            return deepcopy(cached)
        inventory_status = self.inventory.Stock_Status.value_counts().to_dict()
        result = {
            "status": "PASS",
            "checks": self.validate(),
            "record_counts": {key: int(len(frame)) for key, frame in self.tables.items()},
            "inventory_status_counts": {str(k): int(v) for k, v in inventory_status.items()},
            "notes": [
                "The supplied scenario table has 19 rows (CS01-CS19), while the challenge brief and workbook README describe 20 scenarios.",
                "The supplied inventory table has 200 rows: 10 distributors x 20 SKUs. This complete matrix conflicts with the README's 100-row count.",
                "All 10 distributor mappings are covered for all 20 SKUs; no synthetic source row was fabricated to force the stated counts.",
            ],
        }
        self._validation_summary_cache = deepcopy(result)
        return deepcopy(result)
