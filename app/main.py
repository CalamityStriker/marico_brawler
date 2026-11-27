from __future__ import annotations

from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .data import Dataset
from .engine import AgentEngine, LANGUAGES
from .store import Store

ROOT = Path(__file__).resolve().parents[1]
data = Dataset(ROOT)
store = Store(os.getenv("MARICO_DB_PATH", str(ROOT / "marico_demo.sqlite3")))
engine = AgentEngine(data, store)

app = FastAPI(
    title="Marico Intelligent Sales Agent",
    description="Consent-safe synthetic-data telecalling prototype with order validation and structured demo capture.",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")

class StartCall(BaseModel):
    retailer_id: str = Field(min_length=1, max_length=20)

class MessageInput(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    confidence: float = Field(default=1.0, ge=0, le=1)

class LanguageInput(BaseModel):
    language: str

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "app" / "static" / "index.html")

@app.get("/health")
def health():
    return {"status": "ok", "service": "marico-sales-agent", "dataset": "loaded", "version": "1.0.0"}

@app.get("/api/dashboard")
def dashboard():
    metrics = data.dashboard()
    metrics["operational_records"] = store.counts()
    return metrics

@app.get("/api/data-quality")
def data_quality():
    return data.validation_summary()

@app.get("/api/retailers")
def retailers(q: str = ""):
    rows = data.all_retailers(q)
    for row in rows:
        pref = data.preference(row["Retailer_ID"]) or {}
        source_dnc = str(pref.get("Do_Not_Call_Flag", "No")).strip().lower() in {"yes", "true", "1"}
        row["do_not_call"] = store.is_dnc(row["Retailer_ID"], source_dnc)
        row["preferred_calling_window"] = pref.get("Preferred_Calling_Window")
        row["typical_order_value_inr"] = pref.get("Typical_Order_Value_INR")
    return {"items": rows, "count": len(rows)}

@app.get("/api/retailers/{retailer_id}/context")
def retailer_context(retailer_id: str):
    try:
        context = data.context(retailer_id)
    except KeyError:
        raise HTTPException(404, "Retailer not found")
    pref = context["preferences"]
    source_dnc = str(pref.get("Do_Not_Call_Flag", "No")).strip().lower() in {"yes", "true", "1"}
    context["do_not_call"] = store.is_dnc(retailer_id, source_dnc)
    return context

@app.post("/api/calls")
def start_call(payload: StartCall):
    try:
        result = engine.start_call(payload.retailer_id)
    except KeyError:
        raise HTTPException(404, "Retailer not found")
    if not result.get("eligible"):
        raise HTTPException(409, result)
    return result

@app.post("/api/calls/{call_id}/message")
def send_message(call_id: str, payload: MessageInput):
    try:
        return engine.respond(call_id, payload.message, payload.confidence)
    except KeyError:
        raise HTTPException(404, "Call session not found")

@app.post("/api/calls/{call_id}/language")
def set_language(call_id: str, payload: LanguageInput):
    try:
        return engine.set_language(call_id, payload.language)
    except KeyError:
        raise HTTPException(404, "Call session not found")
    except ValueError as exc:
        raise HTTPException(422, str(exc))

@app.post("/api/calls/{call_id}/review")
def review_order(call_id: str):
    try:
        return engine.request_confirmation(call_id)
    except KeyError:
        raise HTTPException(404, "Call session not found")
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))

@app.get("/api/orders")
def orders():
    return {"items": store.list_rows("orders"), "count": store.counts()["orders"]}

@app.get("/api/callbacks")
def callbacks():
    return {"items": store.list_rows("callbacks"), "count": store.counts()["callbacks"]}

@app.get("/api/escalations")
def escalations():
    return {"items": store.list_rows("escalations"), "count": store.counts()["escalations"]}

@app.get("/api/insights")
def insights():
    return {"items": store.list_rows("insights"), "count": store.counts()["insights"]}

@app.get("/api/scenarios")
def scenarios():
    return {"items": data.scenarios.to_dict("records"), "count": len(data.scenarios)}

@app.get("/api/call-plan")
def call_plan():
    """Return a schedule-aware demo call queue; never starts a real phone call."""
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    minute = now.hour * 60 + now.minute
    rows = []
    due = data.purchases.merge(data.preferences[["Retailer_ID", "Purchase_Frequency_Days"]], on="Retailer_ID")
    due["due"] = due.Days_Since_Last_Order >= due.Purchase_Frequency_Days * 0.8
    due_counts = due.groupby("Retailer_ID").due.sum().to_dict()
    for retailer in data.all_retailers():
        pref = data.preference(retailer["Retailer_ID"]) or {}
        source_dnc = str(pref.get("Do_Not_Call_Flag", "No")).strip().lower() in {"yes", "true", "1"}
        blocked = store.is_dnc(retailer["Retailer_ID"], source_dnc)
        window = str(pref.get("Preferred_Calling_Window", ""))
        try:
            start, end = [int(x.split(":")[0]) * 60 + int(x.split(":")[1]) for x in window.split("-")]
            in_window = start <= minute < end
        except Exception:
            in_window = False
        priority = int(due_counts.get(retailer["Retailer_ID"], 0)) * 10 + int(retailer["Estimated_Monthly_Sales_INR"] / 10000)
        rows.append({**retailer, "preferred_calling_window": window, "due_sku_lines": int(due_counts.get(retailer["Retailer_ID"], 0)), "do_not_call": blocked, "in_preferred_window_now": in_window, "eligible_for_live_call": (not blocked and in_window), "demo_priority_score": priority})
    rows.sort(key=lambda x: (x["do_not_call"], not x["in_preferred_window_now"], -x["demo_priority_score"]))
    return {"items": rows, "current_time_ist": now.isoformat(timespec="minutes"), "note": "This is a planning queue only. The prototype does not dial phone numbers."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=False)
