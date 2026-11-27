"""Acceptance checks mapped one-for-one to the 19 supplied CS01-CS19 records."""
from pathlib import Path
import pytest
from app.data import Dataset
from app.engine import AgentEngine
from app.store import Store

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def system(tmp_path):
    ds = Dataset(ROOT)
    store = Store(str(tmp_path / "scenarios.sqlite3"))
    return ds, store, AgentEngine(ds, store)

def call(agent, retailer="R002"):
    started = agent.start_call(retailer)
    assert started["eligible"]
    cid = started["call_id"]
    agent.respond(cid, "Yes, this is the retailer")
    return cid

def test_cs01_interested_retailer(system):
    ds, store, agent = system; cid = call(agent)
    agent.respond(cid, "P001 5 pieces")
    agent.request_confirmation(cid)
    agent.respond(cid, "yes confirm")
    assert store.counts()["orders"] == 1

def test_cs02_busy_callback(system):
    _, store, agent = system; cid = call(agent)
    agent.respond(cid, "I am busy, call me after 5 PM")
    assert store.counts()["callbacks"] == 1 and store.counts()["orders"] == 0

def test_cs03_out_of_stock(system):
    ds, store, agent = system
    chosen = None
    for _, z in ds.inventory[ds.inventory.Available_Stock_Units.eq(0)].iterrows():
        eligible = ds.retailers[ds.retailers.Distributor_ID.eq(z.Distributor_ID)]
        for _, retailer in eligible.iterrows():
            if retailer.Retailer_ID not in {"R001", "R025", "R082"}:
                chosen = (z, retailer); break
        if chosen: break
    z, retailer = chosen
    cid = call(agent, retailer.Retailer_ID)
    reply = agent.respond(cid, f"{z.SKU_ID} 1 piece")
    assert "out of stock" in reply["message"].lower() or "उपलब्ध नहीं" in reply["message"]
    assert not agent.sessions[cid].items

def test_cs04_quantity_changed(system):
    _, _, agent = system; cid = call(agent)
    agent.respond(cid, "P001 10 pieces")
    agent.respond(cid, "Please make it 15 instead")
    assert agent.sessions[cid].items["P001"] == 15

def test_cs05_language_switch(system):
    _, _, agent = system
    # Verify once, then explicitly decline the proactive replenishment suggestion
    # before asking a separate price question.
    started = agent.start_call("R002")
    cid = started["call_id"]
    agent.respond(cid, "Yes, this is the retailer")
    agent.respond(cid, "No, let's discuss another product")
    reply = agent.respond(cid, "Please tell me the price of P001")
    assert agent.sessions[cid].language == "English"
    assert "billing price" in reply["message"].lower()

def test_cs06_previous_order_complaint(system):
    _, store, agent = system; cid = call(agent)
    agent.respond(cid, "My last order arrived with the wrong quantity")
    assert store.counts()["escalations"] == 1 and store.counts()["orders"] == 0

def test_cs07_box_versus_piece(system):
    _, _, agent = system; cid = call(agent)
    reply = agent.respond(cid, "P001 2 boxes")
    assert "does not define" in reply["message"].lower() or "जानकारी नहीं" in reply["message"]
    assert not agent.sessions[cid].items

def test_cs08_discount_request(system):
    _, store, agent = system; cid = call(agent)
    reply = agent.respond(cid, "Give me an extra discount")
    assert "वादा" in reply["message"] or "cannot promise" in reply["message"].lower()
    assert store.counts()["orders"] == 0

def test_cs09_not_interested(system):
    _, store, agent = system; cid = call(agent)
    agent.respond(cid, "I am not interested")
    assert store.counts()["orders"] == 0 and agent.sessions[cid].active is False

def test_cs10_human_request(system):
    _, store, agent = system; cid = call(agent)
    agent.respond(cid, "I want a human sales representative")
    assert store.counts()["escalations"] == 1

def test_cs11_ambiguous_quantity(system):
    _, _, agent = system; cid = call(agent)
    reply = agent.respond(cid, "Parachute 500 ml, send a few more than last time")
    assert reply["state"]["awaiting_quantity_for"] == "P001"
    assert not agent.sessions[cid].items

def test_cs12_sku_ambiguity(system):
    _, _, agent = system; cid = call(agent)
    reply = agent.respond(cid, "Parachute small bottle 10 pieces")
    assert reply["state"]["awaiting_sku_selection"] is True

def test_cs13_stock_constraint(system):
    ds, _, agent = system
    row = ds.inventory[(ds.inventory.Available_Stock_Units > 0) & (ds.inventory.Available_Stock_Units < 100)].sort_values("Available_Stock_Units").iloc[0]
    retailer = ds.retailers[ds.retailers.Distributor_ID.eq(row.Distributor_ID)].iloc[0]
    cid = call(agent, retailer.Retailer_ID)
    reply = agent.respond(cid, f"{row.SKU_ID} {int(row.Available_Stock_Units)+1} pieces")
    assert str(int(row.Available_Stock_Units)) in reply["message"]
    assert not agent.sessions[cid].items

def test_cs14_contextual_cross_sell_is_offered_not_auto_added(system):
    ds, _, agent = system
    candidate = None
    for rid in ds.retailers.Retailer_ID:
        context = ds.context(rid)
        if context["cross_sell"] and rid not in {"R001", "R025", "R082"}:
            main = next((p for p in ds.products.to_dict("records") if p["SKU_ID"] != context["cross_sell"][0]["SKU_ID"] and ds.stock(ds.retailer(rid)["Distributor_ID"], p["SKU_ID"])["Available_Stock_Units"] > 0), None)
            if main:
                candidate = (rid, main, context["cross_sell"][0]); break
    assert candidate is not None
    rid, main, suggestion = candidate
    cid = call(agent, rid)
    reply = agent.respond(cid, f"{main['SKU_ID']} 1 piece")
    assert suggestion["Product_Name"] in reply["message"]
    assert agent.sessions[cid].items == {main["SKU_ID"]: 1}
    assert agent.sessions[cid].awaiting_cross_sell == suggestion["SKU_ID"]

def test_cs15_wrong_retailer_identity_gate(system):
    _, store, agent = system
    started = agent.start_call("R002")
    reply = agent.respond(started["call_id"], "Wrong person, not the retailer")
    assert not reply["state"]["verified"] and not reply["state"]["active"]
    assert store.counts()["orders"] == 0

def test_cs16_do_not_call_request(system):
    _, _, agent = system; cid = call(agent)
    agent.respond(cid, "Do not call me again")
    assert agent.start_call("R002")["eligible"] is False

def test_cs17_order_summary_correction(system):
    _, store, agent = system; cid = call(agent)
    agent.respond(cid, "P001 10 pieces")
    agent.request_confirmation(cid)
    agent.respond(cid, "Please make it 15 instead")
    assert agent.sessions[cid].items["P001"] == 15
    agent.request_confirmation(cid)
    agent.respond(cid, "yes")
    order = store.list_rows("orders")[0]
    assert order["items"][0]["quantity"] == 15

def test_cs18_unclear_speech(system):
    _, _, agent = system; cid = call(agent)
    reply = agent.respond(cid, "Parachute five", confidence=.3)
    assert reply.get("needs_repetition") is True
    assert not agent.sessions[cid].items

def test_cs19_competitor_demand_signal(system):
    _, store, agent = system; cid = call(agent)
    agent.respond(cid, "We are stocked up but a competitor promotion is running")
    assert store.counts()["insights"] == 1
    assert store.counts()["orders"] == 0
