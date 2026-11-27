from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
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
        unique_checks = [("retailers", "Retailer_ID"), ("products", "SKU_ID"), ("preferences", "Retailer_ID"), ("inventory", ["Distributor_ID", "SKU_ID"]), ("purchases", "Transaction_ID"), ("scenarios", "Scenario_ID")]
        for table, key in unique_checks:
            if self.tables[table].duplicated(key).any():
                issues.append(f"{table}: duplicate key {key}")
        r, p, h, inv, pref = (self.tables[k] for k in ("retailers", "products", "purchases", "inventory", "preferences"))
        retailer_ids, sku_ids = set(r.Retailer_ID), set(p.SKU_ID)
        if not set(h.Retailer_ID).issubset(retailer_ids): issues.append("purchases: unknown Retailer_ID")
        if not set(h.SKU_ID).issubset(sku_ids): issues.append("purchases: unknown SKU_ID")
        if not set(pref.Retailer_ID).issubset(retailer_ids): issues.append("preferences: unknown Retailer_ID")
        if not set(inv.SKU_ID).issubset(sku_ids): issues.append("inventory: unknown SKU_ID")
        if not set(r.Distributor_ID).issubset(set(inv.Distributor_ID)): issues.append("inventory: missing retailer distributor mapping")
        expected = {(d, s) for d in r.Distributor_ID.unique() for s in p.SKU_ID.unique()}
        actual = set(zip(inv.Distributor_ID, inv.SKU_ID))
        if expected != actual:
            issues.append(f"inventory: distributor-SKU coverage mismatch ({len(expected - actual)} missing, {len(actual - expected)} extra)")
        if (inv.Available_Stock_Units < 0).any(): issues.append("inventory: negative stock")
        if (p.Distributor_Billing_Price_INR < 0).any(): issues.append("products: negative billing price")
        if (p.Distributor_Billing_Price_INR > p.MRP_INR).any(): issues.append("products: billing price exceeds MRP")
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

    def stock(self, distributor_id: str, sku_id: str) -> dict[str, Any] | None:
        rows = self.inventory[(self.inventory.Distributor_ID == distributor_id) & (self.inventory.SKU_ID == sku_id)]
        return rows.iloc[0].to_dict() if len(rows) else None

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
        pref = self.preference(retailer_id) or {}
        history = self.purchases[self.purchases.Retailer_ID == retailer_id].merge(self.products, on="SKU_ID", how="left")
        history = history.merge(self.inventory[self.inventory.Distributor_ID == retailer["Distributor_ID"]], on=["SKU_ID"], how="left")
        history["Purchase_Frequency_Days"] = pref.get("Purchase_Frequency_Days", 30)
        history["Is_Due"] = history.Days_Since_Last_Order >= history.Purchase_Frequency_Days * 0.8
        history["Suggested_Units"] = history.Average_Monthly_Quantity_Units.mul(history.Purchase_Frequency_Days / 30).round().clip(lower=1).astype(int)
        recs = history[history.Is_Due & (history.Available_Stock_Units > 0)].copy()
        recs["Suggested_Units"] = recs[["Suggested_Units", "Available_Stock_Units"]].min(axis=1).astype(int)
        recs["Reason"] = recs.apply(lambda x: f"{int(x.Days_Since_Last_Order)} days since last order; usual cycle {int(x.Purchase_Frequency_Days)} days", axis=1)
        recs = recs.sort_values(["Days_Since_Last_Order", "Distributor_Billing_Price_INR"], ascending=[False, False])
        return {
            "retailer": retailer,
            "preferences": pref,
            "purchase_history": history.sort_values("Days_Since_Last_Order", ascending=False).to_dict("records"),
            "recommendations": recs.head(6).to_dict("records"),
            "cross_sell": self.cross_sell(retailer_id),
            "inventory_snapshot_date": str(self.inventory.Last_Updated.max()),
        }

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
            if product and stock and int(stock["Available_Stock_Units"]) > 0:
                result.append({**product, "Available_Stock_Units": int(stock["Available_Stock_Units"]), "Reason": raw})
        return result[:1]

    def dashboard(self) -> dict[str, Any]:
        r, p, h, inv, pref = self.retailers, self.products, self.purchases, self.inventory, self.preferences
        enriched = h.merge(p[["SKU_ID", "Brand", "Product_Name", "Distributor_Billing_Price_INR"]], on="SKU_ID")
        enriched["Estimated_Monthly_Billing_Value_INR"] = enriched.Average_Monthly_Quantity_Units * enriched.Distributor_Billing_Price_INR
        due = h.merge(pref[["Retailer_ID", "Purchase_Frequency_Days"]], on="Retailer_ID")
        due["Is_Due"] = due.Days_Since_Last_Order >= due.Purchase_Frequency_Days * 0.8
        brand = enriched.groupby("Brand").Estimated_Monthly_Billing_Value_INR.sum().sort_values(ascending=False)
        top_sku = enriched.groupby(["SKU_ID", "Product_Name"]).Estimated_Monthly_Billing_Value_INR.sum().sort_values(ascending=False).head(5)
        updated = pd.to_datetime(inv.Last_Updated, errors="coerce").max()
        age = (date.today() - updated.date()).days if pd.notna(updated) else None
        dnc = pref.Do_Not_Call_Flag.astype(str).str.strip().str.lower().isin(["yes", "true", "1"])
        return {
            "retailers": int(len(r)), "products": int(len(p)), "purchase_records": int(len(h)),
            "distributors": int(inv.Distributor_ID.nunique()), "inventory_rows": int(len(inv)),
            "scenario_records": int(len(self.scenarios)), "dnc_retailers": int(dnc.sum()),
            "callable_retailers": int(len(r) - dnc.sum()),
            "inventory_out_of_stock": int((inv.Available_Stock_Units == 0).sum()),
            "inventory_low_stock": int((inv.Stock_Status == "Low stock").sum()),
            "inventory_available": int((inv.Stock_Status == "Available").sum()),
            "inventory_snapshot_date": str(updated.date()) if pd.notna(updated) else None,
            "inventory_snapshot_age_days": age,
            "monthly_estimated_units": int(h.Average_Monthly_Quantity_Units.sum()),
            "monthly_estimated_billing_value_inr": int(enriched.Estimated_Monthly_Billing_Value_INR.sum()),
            "average_estimated_monthly_billing_value_per_retailer_inr": round(float(enriched.groupby("Retailer_ID").Estimated_Monthly_Billing_Value_INR.sum().mean()), 2),
            "due_purchase_lines": int(due.Is_Due.sum()), "due_purchase_lines_pct": round(float(due.Is_Due.mean() * 100), 1),
            "retailers_with_due_lines": int(due.groupby("Retailer_ID").Is_Due.any().sum()),
            "language_mix": r.Preferred_Language.value_counts().to_dict(),
            "brand_estimated_monthly_value_inr": {str(k): int(v) for k, v in brand.items()},
            "top_skus_estimated_monthly_value_inr": [{"sku_id": str(idx[0]), "product_name": str(idx[1]), "value_inr": int(val)} for idx, val in top_sku.items()],
        }

    def validation_summary(self) -> dict[str, Any]:
        inventory_status = self.inventory.Stock_Status.value_counts().to_dict()
        return {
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
