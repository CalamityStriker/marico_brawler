from pathlib import Path

import pytest

from app.data import Dataset
from app.engine import AgentEngine
from app.nlu import LocalIntentParser
from app.store import Store

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def data():
    return Dataset(ROOT)


class FakeParser:
    enabled = True
    confidence_threshold = 0.82

    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def parse(self, utterance, language="English"):
        self.calls.append((utterance, language))
        return self.payload


def parsed(data, **overrides):
    product = data.product("P001")
    value = {
        "intent": "order", "sku_id": "P001", "brand": product["Brand"],
        "product_name": product["Product_Name"], "pack_size": product["Pack_Size"],
        "quantity": 3, "quantity_unit": "sellable_units", "language": "Tamil",
        "confidence": 0.95,
    }
    value.update(overrides)
    return value


def verified_call(engine, retailer_id="R002"):
    started = engine.start_call(retailer_id)
    call_id = started["call_id"]
    engine.respond(call_id, "Yes, this is the retailer")
    return call_id


def test_instance_json_parser_is_static_and_handles_model_wrapped_json(data):
    parser = LocalIntentParser(data)
    result = parser._parse_json('prefix\n{"intent":"order","quantity":3}\nsuffix')
    assert result == {"intent": "order", "quantity": 3}
    assert parser._parse_json("model returned no JSON") is None


def test_nlu_validation_requires_exact_catalogue_tuple(data):
    parser = LocalIntentParser(data)
    value = parsed(data, brand="Wrong brand")
    result = parser._validate(value)
    assert result["sku_id"] is None
    assert result["brand"] is None


def test_nlu_validation_rejects_boolean_out_of_range_and_invalid_units(data):
    parser = LocalIntentParser(data)
    result = parser._validate(parsed(data, quantity=True, quantity_unit="cartons", confidence=9))
    assert result["quantity"] is None
    assert result["quantity_unit"] == "unknown"
    assert result["confidence"] == 1
    result = parser._validate(parsed(data, quantity=5001))
    assert result["quantity"] is None


def test_nlu_disabled_is_zero_cost_and_returns_none(data, monkeypatch):
    monkeypatch.delenv("MARICO_NLU_MODEL", raising=False)
    parser = LocalIntentParser(data)
    assert parser.enabled is False
    assert parser.parse("முடி எண்ணெய் வேண்டும்", "Tamil") is None


def test_semantic_order_uses_validated_sku_and_existing_stock_rules(data, tmp_path):
    engine = AgentEngine(data, Store(str(tmp_path / "nlu-order.sqlite3")))
    engine.intent_parser = FakeParser(parsed(data))
    call_id = verified_call(engine)
    response = engine.respond(call_id, "எனக்கு அது வேண்டும் மூன்று")
    assert engine.sessions[call_id].items == {"P001": 3}
    assert response["order_preview"]["items"][0]["sku_id"] == "P001"


def test_semantic_order_without_exact_sku_asks_product(data, tmp_path):
    engine = AgentEngine(data, Store(str(tmp_path / "nlu-unknown.sqlite3")))
    engine.intent_parser = FakeParser(parsed(data, sku_id=None, brand=None, product_name=None, pack_size=None))
    call_id = verified_call(engine)
    response = engine.respond(call_id, "அது வேண்டும்")
    assert engine.sessions[call_id].items == {}
    assert "which" in response["message"].lower() or "कौन-सा" in response["message"]


def test_semantic_model_cannot_confirm_an_order(data, tmp_path):
    engine = AgentEngine(data, Store(str(tmp_path / "nlu-confirm.sqlite3")))
    engine.intent_parser = FakeParser(parsed(data, intent="confirm_order"))
    call_id = verified_call(engine)
    engine.respond(call_id, "P001 3 pieces")
    engine.request_confirmation(call_id)
    # Pending confirmation deliberately prevents any LLM call and does not commit.
    before = len(engine.intent_parser.calls)
    response = engine.respond(call_id, "உறுதி")
    assert engine.store.counts()["orders"] == 0
    assert len(engine.intent_parser.calls) == before
    assert engine.sessions[call_id].awaiting_confirmation is True


def test_semantic_handoff_stops_automated_selling(data, tmp_path):
    engine = AgentEngine(data, Store(str(tmp_path / "nlu-handoff.sqlite3")))
    engine.intent_parser = FakeParser(parsed(data, intent="human_handoff", sku_id=None,
                                              brand=None, product_name=None, pack_size=None,
                                              quantity=None))
    call_id = verified_call(engine)
    engine.respond(call_id, "எனக்கு ஒருவரிடம் பேச வேண்டும்")
    session = engine.sessions[call_id]
    assert session.handoff_pending and not session.active
    assert engine.store.counts()["escalations"] == 1
    engine.respond(call_id, "P001 3 pieces")
    assert session.items == {}


def test_low_confidence_semantic_result_is_not_applied(data, tmp_path):
    engine = AgentEngine(data, Store(str(tmp_path / "nlu-low-confidence.sqlite3")))
    engine.intent_parser = FakeParser(parsed(data, confidence=0.3))
    call_id = verified_call(engine)
    response = engine.respond(call_id, "எனக்கு அது வேண்டும்")
    assert engine.sessions[call_id].items == {}
    assert "products" in response["message"].lower() or "SKU" in response["message"]


def test_nlu_callback_is_scheduled_for_human_not_called(data, tmp_path):
    engine = AgentEngine(data, Store(str(tmp_path / "nlu-callback.sqlite3")))
    engine.intent_parser = FakeParser(parsed(data, intent="callback", sku_id=None,
                                              brand=None, product_name=None, pack_size=None,
                                              quantity=None))
    call_id = verified_call(engine)
    engine.respond(call_id, "பிறகு அழைக்கவும்")
    assert engine.store.counts()["callbacks"] == 1
    callback = engine.store.list_rows("callbacks")[0]
    assert callback["status"] == "PENDING_HUMAN_SCHEDULING"
    assert engine.store.counts()["orders"] == 0


def test_translation_locks_product_pack_price_and_quantity_tokens(data):
    parser = LocalIntentParser(data)
    source = (
        "Please review P001 Parachute Coconut Oil 500 ml x 12 and Saffola Gold 1 litre. "
        "Estimated billing value ₹1,250. Shall I confirm this demo order?"
    )
    product_values = [
        "Parachute Coconut Oil", "Saffola Gold", "500 ml", "1 litre", "P001", "₹1,250", "12"
    ]
    protected, replacements = parser._lock_translation_slots(source, product_values)
    assert "Parachute Coconut Oil" not in protected
    assert "₹1,250" not in protected
    assert len(replacements) >= 7
    translated = "[regional translation] " + " ".join(replacements)
    restored = parser._restore_translation_slots(translated, replacements)
    assert restored is not None
    for value in ("Parachute Coconut Oil", "500 ml", "Saffola Gold", "1 litre", "₹1,250", "12"):
        assert value in restored


def test_translation_fails_closed_when_model_changes_locked_slots():
    from app.nlu import LocalIntentParser

    locked = {"ZXQMARICO000XQZ": "₹1,250", "ZXQMARICO001XQZ": "500 ml"}
    assert LocalIntentParser._restore_translation_slots("தமிழ் ₹1,250", locked) is None
    assert LocalIntentParser._restore_translation_slots(
        "தமிழ் ZXQMARICO000XQZ ZXQMARICO000XQZ ZXQMARICO001XQZ", locked
    ) is None
    assert LocalIntentParser._restore_translation_slots(
        "தமிழ் ZXQMARICO000XQZ ZXQMARICO001XQZ 99", locked
    ) is None


def test_translation_restores_repeated_tokens_independently(data):
    parser = LocalIntentParser(data)
    source = "Parachute Coconut Oil 500 ml, then Parachute Coconut Oil 500 ml again."
    locked, replacements = parser._lock_translation_slots(source, ["Parachute Coconut Oil", "500 ml"])
    assert len(replacements) == 4
    tokens = list(replacements)
    translated = f"{tokens[0]} {tokens[2]} / {tokens[1]} {tokens[3]}"
    restored = parser._restore_translation_slots(translated, replacements)
    assert restored == "Parachute Coconut Oil 500 ml / Parachute Coconut Oil 500 ml"


def test_marathi_preference_is_not_overwritten_by_shared_devanagari_script(data, tmp_path):
    engine = AgentEngine(data, Store(str(tmp_path / "marathi-script.sqlite3")))
    from app.engine import CallSession
    session = CallSession(call_id="marathi", retailer_id="R002", language="Marathi")
    engine._detect_language(session, "हो, मला Parachute 500 ml पाहिजे")
    assert session.language == "Marathi"


def test_translation_protects_retailer_identity_and_demo_order_reference(data):
    parser = LocalIntentParser(data)
    retailer_name = data.retailer("R002")["Retailer_Name"]
    source = f"Thank you {retailer_name}. Demo order DEMO-AB12 has 4 Parachute 500 ml units."
    protected, replacements = parser._lock_translation_slots(
        source, [retailer_name, "DEMO-AB12", "Parachute", "500 ml", "4"]
    )
    restored = parser._restore_translation_slots("தமிழ் " + " ".join(replacements), replacements)
    assert restored is not None
    assert retailer_name in restored
    assert "DEMO-AB12" in restored
    assert "Parachute" in restored
    assert "500 ml" in restored
    assert "4" in restored


def test_translation_failure_resets_metrics_for_fail_closed_evaluation(data, monkeypatch):
    parser = LocalIntentParser(data)
    parser.model_name = "fake-model"
    parser.last_metrics = {"output_tokens": 88}
    monkeypatch.setattr(parser, "_load", lambda: (_ for _ in ()).throw(RuntimeError("model unavailable")))
    try:
        parser.translate_text("Hello 5", "Tamil")
    except RuntimeError:
        pass
    assert parser.last_metrics == {}


def test_multilingual_nlu_holdout_is_balanced_and_catalogue_grounded():
    import json
    from collections import Counter
    fixture = ROOT / "tests/fixtures/nlu_eval.jsonl"
    rows = [json.loads(line) for line in fixture.read_text(encoding="utf-8").splitlines() if line.strip()]
    languages = Counter(row["language"] for row in rows)
    assert len(rows) == 121
    assert len(languages) == 11
    assert set(languages.values()) == {11}
    assert all(row["intent"] in {
        "order", "stock_query", "price_query", "callback", "complaint",
        "human_handoff", "discount", "decline", "competitor_insight", "unknown"
    } for row in rows)
    assert all(row.get("sku_id") in {None, *Dataset(ROOT)._product.keys()} for row in rows)


def test_translation_rejects_native_script_digit_injection(data):
    parser = LocalIntentParser(data)
    source = "Please confirm 12 Parachute units at ₹1,250."
    protected, replacements = parser._lock_translation_slots(source, ["12", "₹1,250"])
    assert "12" not in protected
    assert parser._restore_translation_slots("தமிழ் பதில் ௧௨", replacements) is None
    assert parser._restore_translation_slots("ગુજરાતી જવાબ ૧૨", replacements) is None


def test_translation_rejects_malformed_or_invented_lock_tokens(data):
    parser = LocalIntentParser(data)
    protected, replacements = parser._lock_translation_slots("Confirm 12 units", ["12"])
    valid = next(iter(replacements))
    assert parser._restore_translation_slots(f"தமிழ் {valid} பதில்", replacements) == "தமிழ் 12 பதில்"
    assert parser._restore_translation_slots(f"தமிழ் {valid} ZXQMARICOZZZXQZ", replacements) is None
