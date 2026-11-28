"""Adversarial, state-transition and invariant tests beyond the supplied scenarios."""
from pathlib import Path

import pytest

from app.data import Dataset
from app.engine import AgentEngine
from app.store import Store

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def system(tmp_path):
    data = Dataset(ROOT)
    store = Store(str(tmp_path / "adversarial.sqlite3"))
    return data, store, AgentEngine(data, store)


def verified_call(agent, retailer_id="R002"):
    started = agent.start_call(retailer_id)
    assert started["eligible"] is True
    call_id = started["call_id"]
    response = agent.respond(call_id, "Yes, this is the retailer")
    assert response["state"]["verified"] is True
    return call_id


def test_yes_with_quantity_edit_never_confirms_stale_basket(system):
    _, store, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "P001 10 pieces")
    agent.request_confirmation(call_id)

    edit = agent.respond(call_id, "Yes, but change it to 15 pieces")
    session = agent.sessions[call_id]
    assert session.items["P001"] == 15
    assert session.awaiting_confirmation is False
    assert store.counts()["orders"] == 0
    assert edit["state"]["active"] is True

    agent.request_confirmation(call_id)
    agent.respond(call_id, "yes confirm")
    assert store.counts()["orders"] == 1
    assert store.list_rows("orders")[0]["items"][0]["quantity"] == 15


def test_explicit_sku_overrides_proactive_recommendation_slot(system):
    data, _, agent = system
    call_id = verified_call(agent)
    retailer = data.retailer("R002")
    stock = int(data.stock(retailer["Distributor_ID"], "P001")["Available_Stock_Units"])
    reply = agent.respond(call_id, f"P001 {stock + 1} pieces")
    session = agent.sessions[call_id]
    assert session.awaiting_recommendation is None
    assert session.awaiting_quantity_for == "P001"
    assert session.pending_available_qty == stock
    assert str(stock) in reply["message"]
    assert "P013" not in session.items


def test_pack_size_number_in_stock_question_is_not_quantity(system):
    data, _, agent = system
    call_id = verified_call(agent)
    retailer = data.retailer("R002")
    reply = agent.respond(call_id, "Is Parachute 500 ml available in stock?")
    stock = data.stock(retailer["Distributor_ID"], "P001")
    assert retailer["Distributor_ID"] in reply["message"]
    assert str(stock["Available_Stock_Units"]) in reply["message"]
    assert agent.sessions[call_id].items == {}
    assert agent.sessions[call_id].awaiting_quantity_for is None


def test_product_and_pack_utterance_is_not_consumed_as_recommendation_quantity(system):
    _, _, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "Parachute 500 ml 10 pieces")
    assert agent.sessions[call_id].items == {"P001": 10}


def test_recommendation_acceptance_with_quantity_is_supported(system):
    _, _, agent = system
    call_id = verified_call(agent)
    session = agent.sessions[call_id]
    recommended = session.awaiting_recommendation
    assert recommended
    reply = agent.respond(call_id, "yes, 7 pieces")
    assert session.items == {recommended: 7}
    assert session.awaiting_recommendation is None
    assert session.awaiting_quantity_for is None
    assert "7" in reply["message"]


def test_low_moq_rejection_keeps_pending_sku_editable(system):
    _, _, agent = system
    call_id = verified_call(agent)
    agent.data._product["P001"]["MOQ_Units"] = 5
    reply = agent.respond(call_id, "P001 2 pieces")
    assert "minimum order quantity" in reply["message"].lower()
    assert agent.sessions[call_id].awaiting_quantity_for == "P001"
    agent.respond(call_id, "5 pieces")
    assert agent.sessions[call_id].items == {"P001": 5}
    assert agent.sessions[call_id].awaiting_quantity_for is None


def test_dnc_before_identity_and_low_asr_confidence_is_honoured(system):
    _, store, agent = system
    started = agent.start_call("R002")
    reply = agent.respond(started["call_id"], "Please stop calling me", confidence=0.1)
    assert store.is_dnc("R002") is True
    assert reply["state"]["active"] is False
    assert agent.start_call("R002")["eligible"] is False
    assert reply["state"]["verified"] is False


def test_human_handoff_stops_future_automated_order_capture(system):
    _, store, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "P001 5 pieces")
    handoff = agent.respond(call_id, "Please connect me to a human sales representative")
    assert handoff["state"]["handoff_pending"] is True
    assert handoff["state"]["active"] is False
    blocked = agent.respond(call_id, "P002 8 pieces")
    assert "human sales representative" in blocked["message"].lower()
    assert agent.sessions[call_id].items == {"P001": 5}
    assert store.counts()["orders"] == 0
    with pytest.raises(PermissionError):
        agent.request_confirmation(call_id)


def test_complaint_stops_sell_flow_until_human_resolution(system):
    _, store, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "P001 5 pieces")
    agent.respond(call_id, "My last order arrived with the wrong quantity")
    assert agent.sessions[call_id].handoff_pending is True
    assert store.counts()["escalations"] == 1
    assert store.counts()["orders"] == 0


def test_stock_is_revalidated_at_final_confirmation(system):
    data, store, agent = system
    call_id = verified_call(agent)
    retailer = data.retailer("R002")
    original = int(data.stock(retailer["Distributor_ID"], "P001")["Available_Stock_Units"])
    agent.respond(call_id, "P001 5 pieces")
    agent.request_confirmation(call_id)

    # Simulate distributor stock falling after order review but before final consent.
    data.update_stock_snapshot(retailer["Distributor_ID"], "P001", Available_Stock_Units=2, Stock_Status="Low stock")
    reply = agent.respond(call_id, "yes confirm")
    assert store.counts()["orders"] == 0
    assert agent.sessions[call_id].awaiting_confirmation is False
    assert agent.sessions[call_id].awaiting_quantity_for == "P001"
    assert "2 units" in reply["message"].lower()
    data.update_stock_snapshot(retailer["Distributor_ID"], "P001", Available_Stock_Units=original, Stock_Status="Available")


def test_ambiguous_pack_followup_resolves_without_adding_wrong_sku(system):
    _, _, agent = system
    call_id = verified_call(agent)
    response = agent.respond(call_id, "Parachute small bottle 10 pieces")
    assert response["state"]["awaiting_sku_selection"] is True
    assert agent.sessions[call_id].items == {}
    reply = agent.respond(call_id, "200 ml")
    assert agent.sessions[call_id].items == {"P002": 10}
    assert "200 ml" in reply["message"]


def test_multi_sku_unrecognised_line_rejects_entire_utterance(system):
    _, _, agent = system
    call_id = verified_call(agent)
    reply = agent.respond(call_id, "P001 5 pieces and Unlisted Brand 4 pieces")
    assert "not changed" in reply["message"].lower() or "no lines were added" in reply["message"].lower()
    assert agent.sessions[call_id].items == {}


def test_multi_sku_out_of_stock_second_line_does_not_partially_add_first(system):
    data, _, agent = system
    call_id = verified_call(agent)
    retailer = data.retailer("R002")
    zero = data.inventory[(data.inventory.Distributor_ID == retailer["Distributor_ID"]) & (data.inventory.Available_Stock_Units == 0)]
    assert len(zero)
    sku = str(zero.iloc[0].SKU_ID)
    reply = agent.respond(call_id, f"P001 5 pieces and {sku} 1 piece")
    assert agent.sessions[call_id].items == {}
    assert "out of stock" in reply["message"].lower() or "currently out of stock" in reply["message"].lower()


def test_order_preview_records_snapshot_age_and_live_recheck_requirement(system):
    _, _, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "P001 5 pieces")
    preview = agent.request_confirmation(call_id)["order_preview"]
    assert preview["inventory_validation_basis"] == "SYNTHETIC_DISTRIBUTOR_SNAPSHOT_NOT_LIVE_ERP"
    assert preview["live_stock_recheck_required"] is True
    assert preview["inventory_snapshot_date"] == "2026-11-20"
    assert preview["items"][0]["stock_snapshot_date"] == "2026-11-20"


def test_order_confirmation_accepts_polite_affirmation_after_readback(system):
    _, store, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "P001 3 pieces")
    agent.request_confirmation(call_id)
    agent.respond(call_id, "Yes, confirm please")
    assert store.counts()["orders"] == 1


def test_ordering_phrase_cannot_verify_identity(system):
    _, _, agent = system
    started = agent.start_call("R002")
    reply = agent.respond(started["call_id"], "Place the order")
    assert reply["state"]["verified"] is False
    assert "purchase history" not in reply["message"].lower()


def test_callback_can_be_requested_before_identity_without_context_disclosure(system):
    _, store, agent = system
    started = agent.start_call("R002")
    reply = agent.respond(started["call_id"], "I am busy, call me tomorrow morning")
    assert store.counts()["callbacks"] == 1
    callback = store.list_rows("callbacks")[0]
    assert "tomorrow morning" in callback["requested_window"]
    assert reply["state"]["verified"] is False
    assert agent.sessions[started["call_id"]].active is False


def test_not_now_is_not_silently_converted_into_a_callback(system):
    _, store, agent = system
    call_id = verified_call(agent)
    reply = agent.respond(call_id, "not now")
    assert store.counts()["callbacks"] == 0
    assert store.counts()["orders"] == 0
    assert agent.sessions[call_id].awaiting_recommendation is None
    assert agent.sessions[call_id].active is True


def test_negated_stop_call_phrase_does_not_set_dnc(system):
    _, store, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "Please do not stop calling us")
    assert store.is_dnc("R002") is False
    assert agent.sessions[call_id].active is True


def test_quantity_ranges_are_clarified_instead_of_guessing_an_endpoint(system):
    _, _, agent = system
    call_id = verified_call(agent)
    reply = agent.respond(call_id, "P001 10 to 15 pieces")
    assert agent.sessions[call_id].items == {}
    assert agent.sessions[call_id].awaiting_quantity_for == "P001"
    assert "quantity" in reply["message"].lower() or "how many" in reply["message"].lower()


def test_dozen_colloquial_quantities_are_converted_correctly(system):
    _, _, agent = system
    call_id = verified_call(agent)
    reply = agent.respond(call_id, "P001 2 dozen pieces")
    assert agent.sessions[call_id].items["P001"] == 24
    assert "24" in reply["message"]


def test_concurrent_confirmation_is_idempotent_per_call_session(system):
    from concurrent.futures import ThreadPoolExecutor

    _, store, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "P001 2 pieces")
    agent.request_confirmation(call_id)
    with ThreadPoolExecutor(max_workers=12) as pool:
        replies = list(pool.map(lambda _: agent.respond(call_id, "yes confirm"), range(24)))
    assert store.counts()["orders"] == 1
    assert agent.sessions[call_id].order_id is not None
    assert sum("has been recorded" in reply["message"].lower() for reply in replies) == 1


def test_end_call_discards_unsubmitted_draft_and_cannot_be_confirmed(system):
    _, store, agent = system
    call_id = verified_call(agent)
    agent.respond(call_id, "P001 2 pieces")
    result = agent.end_call(call_id)
    assert result["ended"] is True
    assert result["discarded_unsubmitted_lines"] == 1
    assert result["order_created"] is False
    assert agent.sessions[call_id].items == {}
    assert agent.sessions[call_id].active is False
    assert store.counts()["orders"] == 0
    with pytest.raises(PermissionError):
        agent.request_confirmation(call_id)
