"""Explicit acceptance tests for the six Marico surprise-evaluation scenarios.

Each test starts with a verified synthetic retailer. No test invokes a carrier,
external telephony provider, stock reservation or live OMS endpoint.
"""
from pathlib import Path

import pytest

from app.data import Dataset
from app.engine import AgentEngine
from app.store import Store

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def agent(tmp_path):
    return AgentEngine(Dataset(ROOT), Store(str(tmp_path / "surprise.sqlite3")))


def verified_call(agent, retailer_id="R002"):
    started = agent.start_call(retailer_id)
    assert started["eligible"] is True
    assert started["simulation_only"] is True
    call_id = started["call_id"]
    verification = agent.respond(call_id, "Yes, this is the retailer")
    assert verification["state"]["verified"] is True
    return call_id


def test_surprise_language_switch_hindi_to_english_keeps_sales_context(agent):
    call_id = verified_call(agent, "R002")
    assert agent.sessions[call_id].language == "Hindi"

    reply = agent.respond(call_id, "Please tell me the billing price for Parachute 500 ml")

    assert reply["state"]["language"] == "English"
    product = agent.data.product("P001")
    assert str(product["Distributor_Billing_Price_INR"]) in reply["message"]
    assert agent.store.counts()["orders"] == 0


def test_surprise_out_of_stock_checks_the_retailers_mapped_distributor(agent):
    # R002 is not DNC and D001 reports P012 out of stock in the supplied pack.
    retailer = agent.data.retailer("R002")
    stock = agent.data.stock(retailer["Distributor_ID"], "P012")
    assert int(stock["Available_Stock_Units"]) == 0

    call_id = verified_call(agent, "R002")
    reply = agent.respond(call_id, "Please add P012, 2 pieces")

    assert "out of stock" in reply["message"].lower()
    assert not agent.sessions[call_id].items
    assert agent.store.counts()["orders"] == 0


def test_surprise_incorrect_previous_order_complaint_hands_off_to_human(agent):
    call_id = verified_call(agent)
    reply = agent.respond(call_id, "The previous order was incorrect; wrong quantity was delivered")

    assert reply["state"]["handoff_pending"] is True
    assert reply["state"]["active"] is False
    assert agent.store.counts()["escalations"] == 1
    assert agent.store.counts()["orders"] == 0

    # A handoff is terminal for automated selling, including a later order command.
    later = agent.respond(call_id, "Add Parachute 500 ml 10 pieces")
    assert "human sales representative" in later["message"].lower()
    assert agent.store.counts()["orders"] == 0


def test_surprise_mid_order_quantity_change_invalidates_old_review_and_uses_new_qty(agent):
    call_id = verified_call(agent)
    agent.respond(call_id, "Parachute 500 ml 10 pieces")
    review = agent.request_confirmation(call_id)
    assert review["order_preview"]["items"][0]["quantity"] == 10

    changed = agent.respond(call_id, "Please change it to 15 instead")
    assert agent.sessions[call_id].items["P001"] == 15
    assert changed["state"]["awaiting_confirmation"] is False
    assert agent.store.counts()["orders"] == 0

    revised_review = agent.request_confirmation(call_id)
    assert revised_review["order_preview"]["items"][0]["quantity"] == 15
    agent.respond(call_id, "yes, confirm")

    assert agent.store.counts()["orders"] == 1
    saved = agent.store.list_rows("orders")[0]
    assert saved["items"][0]["quantity"] == 15


def test_surprise_ten_boxes_are_not_assumed_to_mean_ten_pieces(agent):
    call_id = verified_call(agent)
    reply = agent.respond(call_id, "Parachute 500 ml, 10 boxes")

    assert ("does not define" in reply["message"].lower() or "box" in reply["message"].lower() or "बॉक्स" in reply["message"])
    assert not agent.sessions[call_id].items
    assert agent.store.counts()["orders"] == 0


def test_surprise_refusal_with_callback_never_creates_an_order(agent):
    call_id = verified_call(agent)
    reply = agent.respond(call_id, "No order today, please call me tomorrow morning")

    assert agent.store.counts()["callbacks"] == 1
    callback = agent.store.list_rows("callbacks")[0]
    assert callback["status"] == "PENDING_HUMAN_SCHEDULING"
    assert "tomorrow" in callback["requested_window"].lower()
    assert reply["state"]["active"] is False
    assert agent.store.counts()["orders"] == 0
