from pathlib import Path
import pytest
from app.data import Dataset
from app.engine import AgentEngine
from app.store import Store

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def agent(tmp_path):
    return AgentEngine(Dataset(ROOT), Store(str(tmp_path / "test.sqlite3")))

def verified_call(agent, retailer="R002"):
    start = agent.start_call(retailer)
    assert start["eligible"] is True
    call_id = start["call_id"]
    agent.respond(call_id, "Yes, this is the retailer")
    return call_id

def test_dnc_source_flag_blocks_call(agent):
    blocked = agent.start_call("R001")  # Source preference marks R001 as Do Not Call.
    assert blocked["eligible"] is False
    assert blocked["reason"] == "do_not_call"

def test_wrong_person_never_receives_purchase_history(agent):
    start = agent.start_call("R002")
    reply = agent.respond(start["call_id"], "Wrong person, not the owner")
    assert reply["state"]["verified"] is False
    assert "purchase" not in reply["message"].lower()
    assert reply["state"]["active"] is False

def test_order_is_not_saved_before_explicit_confirmation(agent):
    call = verified_call(agent)
    agent.respond(call, "Parachute 500 ml 5 pieces")
    assert agent.store.counts()["orders"] == 0
    agent.request_confirmation(call)
    assert agent.store.counts()["orders"] == 0
    agent.respond(call, "yes, confirm")
    assert agent.store.counts()["orders"] == 1
    order = agent.store.list_rows("orders")[0]
    assert order["confirmation_status"] == "EXPLICIT_RETAILER_CONFIRMATION"
    assert order["status"] == "DEMO_CAPTURED"

def test_stock_limit_is_checked_against_retailer_distributor(agent):
    call = verified_call(agent, "R002")
    # P001 has a known per-distributor stock record; request beyond it.
    retailer = agent.data.retailer("R002")
    stock = agent.data.stock(retailer["Distributor_ID"], "P001")["Available_Stock_Units"]
    reply = agent.respond(call, f"P001 {int(stock)+1} pieces")
    assert str(stock) in reply["message"]
    assert not agent.sessions[call].items

def test_quantity_change_replaces_not_increments(agent):
    call = verified_call(agent)
    agent.respond(call, "Parachute 500 ml 10 pieces")
    reply = agent.respond(call, "Please make it 15 instead")
    assert agent.sessions[call].items["P001"] == 15
    assert agent.sessions[call].items["P001"] != 25

def test_boxes_are_not_converted_without_pack_information(agent):
    call = verified_call(agent)
    reply = agent.respond(call, "Parachute 500 ml 2 boxes")
    assert "does not define" in reply["message"].lower() or "बिक्री योग्य" in reply["message"]
    assert not agent.sessions[call].items

def test_ambiguous_pack_is_clarified(agent):
    call = verified_call(agent)
    reply = agent.respond(call, "Parachute small bottle 10 pieces")
    assert reply["state"]["awaiting_sku_selection"] is True
    assert not agent.sessions[call].items

def test_complaint_creates_human_escalation_not_order(agent):
    call = verified_call(agent)
    agent.respond(call, "My last order arrived with the wrong quantity")
    assert agent.store.counts()["escalations"] == 1
    assert agent.store.counts()["orders"] == 0

def test_busy_retailer_creates_callback_not_order(agent):
    call = verified_call(agent)
    agent.respond(call, "I am busy, call me after 5 PM")
    assert agent.store.counts()["callbacks"] == 1
    assert agent.store.counts()["orders"] == 0

def test_dnc_request_blocks_future_calls(agent):
    call = verified_call(agent)
    agent.respond(call, "Do not call me again")
    assert agent.store.is_dnc("R002") is True
    assert agent.start_call("R002")["eligible"] is False

def test_unauthorised_discount_never_changes_catalogue_price(agent):
    call = verified_call(agent)
    reply = agent.respond(call, "Give me an extra discount")
    assert "cannot promise" in reply["message"].lower() or "वादा" in reply["message"]
    assert agent.store.counts()["orders"] == 0

def test_inventory_query_returns_mapped_distributor_snapshot(agent):
    call = verified_call(agent, "R002")
    reply = agent.respond(call, "Is Parachute 500 ml available in stock?")
    distributor = agent.data.retailer("R002")["Distributor_ID"]
    stock = agent.data.stock(distributor, "P001")
    assert distributor in reply["message"]
    assert str(stock["Available_Stock_Units"]) in reply["message"]
    assert stock["Last_Updated"] in reply["message"]

def test_price_query_uses_billing_price_and_displays_mrp(agent):
    call = verified_call(agent)
    reply = agent.respond(call, "What is the price of P001?")
    product = agent.data.product("P001")
    assert str(product["Distributor_Billing_Price_INR"]) in reply["message"]
    assert str(product["MRP_INR"]) in reply["message"]

def test_explicit_human_request_escalates(agent):
    call = verified_call(agent)
    agent.respond(call, "Please connect me to a sales representative")
    assert agent.store.counts()["escalations"] == 1

def test_multi_sku_hinglish_utterance_keeps_pack_quantities_aligned(agent):
    call = verified_call(agent)
    reply = agent.respond(call, "Parachute Coconut Oil 500 ml ke 15 pieces aur 200 ml ke 10 pieces")
    assert agent.sessions[call].items == {"P001": 15, "P002": 10}
    assert "500 ml x 15" in reply["message"]
    assert "200 ml x 10" in reply["message"]

def test_retailer_can_accept_stock_limited_quantity(agent):
    call = verified_call(agent, "R002")
    retailer = agent.data.retailer("R002")
    stock = int(agent.data.stock(retailer["Distributor_ID"], "P001")["Available_Stock_Units"])
    reply = agent.respond(call, f"P001 {stock + 5} pieces")
    assert agent.sessions[call].pending_available_qty == stock
    agent.respond(call, "yes")
    assert agent.sessions[call].items["P001"] == stock

def test_cross_sell_is_not_added_until_retailer_accepts_and_states_quantity(agent):
    rid = "R004"
    cross_sell = agent.data.context(rid)["cross_sell"][0]
    call = verified_call(agent, rid)
    # Choose the Parachute SKU to trigger the preference-mapped Set Wet suggestion.
    agent.respond(call, "P001 2 pieces")
    assert agent.sessions[call].awaiting_cross_sell == cross_sell["SKU_ID"]
    assert cross_sell["SKU_ID"] not in agent.sessions[call].items
    agent.respond(call, "yes")
    assert agent.sessions[call].awaiting_quantity_for == cross_sell["SKU_ID"]
    agent.respond(call, "3 pieces")
    assert agent.sessions[call].items[cross_sell["SKU_ID"]] == 3

def test_review_while_cross_sell_pending_does_not_add_suggested_sku(agent):
    rid = "R004"
    cross_sell = agent.data.context(rid)["cross_sell"][0]
    call = verified_call(agent, rid)
    agent.respond(call, "P001 2 pieces")
    review = agent.request_confirmation(call)
    assert [x["sku_id"] for x in review["order_preview"]["items"]] == ["P001"]
    agent.respond(call, "yes")
    order = agent.store.list_rows("orders")[0]
    assert [x["sku_id"] for x in order["items"]] == ["P001"]
    assert cross_sell["SKU_ID"] not in [x["sku_id"] for x in order["items"]]


def test_identity_verification_triggers_one_personalised_stock_aware_recommendation(agent):
    start = agent.start_call("R002")
    assert "context" not in start
    reply = agent.respond(start["call_id"], "Yes, this is the retailer")
    assert reply["state"]["verified"] is True
    assert "context" in reply
    assert reply["state"]["awaiting_recommendation"] is True
    assert "distributor" in reply["message"].lower() or "डिस्ट्रीब्यूटर" in reply["message"]


def test_retailer_can_decline_proactive_recommendation_without_order(agent):
    start = agent.start_call("R002")
    call = start["call_id"]
    agent.respond(call, "Yes, this is the retailer")
    reply = agent.respond(call, "No, not this time")
    assert agent.sessions[call].awaiting_recommendation is None
    assert not agent.sessions[call].items
    assert agent.store.counts()["orders"] == 0
    assert "not add" in reply["message"].lower() or "नहीं जोड़" in reply["message"]
