from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any
import re
import uuid
import heapq
from threading import Lock, RLock
from contextlib import contextmanager
from time import monotonic
from typing import Iterator

from .data import Dataset
from .store import Store
from .llm import LanguageRealizer
from .nlu import LocalIntentParser

# Confirmation is deliberately exact. A prefix match such as "yes, change it to 15"
# must never submit the previous basket. Longer utterances are interpreted as edits or
# clarification requests; only an unambiguous standalone affirmative can commit.
YES = {
    "yes", "yeah", "yep", "yup", "haan", "ha", "ji", "हाँ", "हां", "बिल्कुल",
    "bilkul", "confirm", "confirmed", "confirm order", "yes confirm", "yes please",
    "yes go ahead", "yeah go ahead", "go ahead", "go ahead please", "place it",
    "place the order", "proceed", "i confirm", "i confirm the order", "haan ji",
    "haan bilkul", "ठीक है", "theek hai", "kar dijiye", "kar do",
}
NO = {"no", "nope", "nahi", "nahin", "no thanks", "no thank you", "not now", "cancel", "cancel order", "do not place", "don't place", "mat kijiye"}
LANGUAGES = {
    "Hindi": "hi-IN", "English": "en-IN", "Tamil": "ta-IN", "Gujarati": "gu-IN",
    "Marathi": "mr-IN", "Telugu": "te-IN", "Kannada": "kn-IN", "Malayalam": "ml-IN",
    "Bengali": "bn-IN", "Odia": "or-IN", "Assamese": "as-IN",
}

HINDI = {
    "hello": "नमस्ते {name} जी। मैं Marico से बोल रहा हूँ। क्या आप {name} जी ही बोल रहे हैं?",
    "verified": "धन्यवाद। आपकी पिछली खरीद और डिस्ट्रीब्यूटर की उपलब्धता देखकर मदद करूँगा। अभी किस उत्पाद की ज़रूरत है?",
    "verified_recommendation": "धन्यवाद {name} जी। {product} आपके सामान्य खरीद चक्र के आधार पर दोबारा लेने योग्य हो सकता है। आपके mapped distributor के {stock_as_of} वाले snapshot में {stock} यूनिट दर्ज हैं ({stock_age_days} दिन पुराने); यह live stock check या reservation नहीं है। क्या इसे लेना चाहेंगे? सुझाई गई मात्रा {qty} यूनिट है; अंतिम मात्रा आप तय करेंगे।",
    "recommendation_no": "कोई बात नहीं। मैं इसे ऑर्डर में नहीं जोड़ूँगा। क्या किसी दूसरे उत्पाद की ज़रूरत है?",
    "ask_product": "कौन-सा Marico उत्पाद और कौन-सा पैक चाहिए?",
    "ask_quantity": "कितनी मात्रा चाहिए? कृपया पीस या पैक में बताइए।",
    "ambiguous": "मैं सही SKU चुनना चाहता हूँ। कृपया पैक साइज़ बताइए: {choices}।",
    "quantity_clarify": "मात्रा स्पष्ट नहीं है। कृपया कुल पीस/पैक की संख्या बताइए।",
    "boxes": "इस डेटा में एक बॉक्स में कितने बिक्री योग्य पीस हैं, इसकी जानकारी नहीं है। कृपया पीस में बताइए; मैं अनुमान नहीं लगाऊँगा।",
    "stock": "इस डिस्ट्रीब्यूटर के पास {available} यूनिट उपलब्ध हैं; आपने {requested} माँगे हैं। क्या {available} यूनिट रखें या मात्रा बदलें?",
    "out": "यह उत्पाद अभी डिस्ट्रीब्यूटर के पास उपलब्ध नहीं है। {alternative} उपलब्ध विकल्प है। क्या आप इसे देखना चाहेंगे?",
    "added": "ठीक है, {product} के {qty} {unit} जोड़ दिए हैं। मौजूदा ऑर्डर में कुल {total} आइटम लाइन हैं।",
    "summary": "ऑर्डर का सारांश: {summary}। अनुमानित बिलिंग राशि ₹{value:,.0f} है। स्टॉक {stock_as_of} के synthetic snapshot ({stock_age_days} दिन पुराने) से जाँचा गया है; live reservation नहीं हुआ है। क्या मैं यह डेमो ऑर्डर दर्ज करूँ?",
    "confirmed": "धन्यवाद। ऑर्डर {order_id} डेमो सिस्टम में सफलतापूर्वक दर्ज हुआ है। यह वास्तविक डिस्ट्रीब्यूटर ERP में नहीं भेजा गया है।",
    "not_confirmed": "ठीक है, ऑर्डर अभी दर्ज नहीं किया गया। आप मात्रा बदल सकते हैं या बातचीत समाप्त कर सकते हैं।",
    "callback": "ठीक है, मैं अभी ऑर्डर का दबाव नहीं डालूँगा। आपकी कॉल-बैक रिक्वेस्ट दर्ज कर रहा हूँ: {window}।",
    "human": "ज़रूर। मैं आपकी बात सेल्स प्रतिनिधि तक पहुँचाने के लिए अनुरोध दर्ज कर रहा हूँ।",
    "complaint": "असुविधा के लिए खेद है। मैं पिछली डिलीवरी की शिकायत दर्ज कर रहा हूँ और इसे मानव प्रतिनिधि तक भेजूँगा।",
    "discount": "मैं बिना स्वीकृत योजना के अतिरिक्त छूट का वादा नहीं कर सकता। बिलिंग कीमत केवल दिए गए डेटा के अनुसार बताई जा सकती है।",
    "dnc": "आपकी बात मान ली। इस डेमो में इस नंबर/आउटलेट के लिए आगे की कॉल रोक दी गई है।",
    "wrong": "समझ गया। मैं इस व्यक्ति के साथ कोई रिटेलर या खरीद जानकारी साझा नहीं करूँगा। धन्यवाद।",
    "refuse": "कोई बात नहीं। मैं ऑर्डर नहीं बनाऊँगा। आपका समय देने के लिए धन्यवाद।",
    "clarify": "माफ़ कीजिए, मैं SKU या मात्रा ठीक से समझ नहीं पाया। कृपया दोबारा बताइए।",
    "insight": "समझ गया। अभी ऑर्डर नहीं बनाऊँगा। आपकी प्रतिस्पर्धी ऑफ़र संबंधी जानकारी नोट कर ली है।",
    "cross_sell": "एक सुझाव है: {product} आपकी खरीद पसंद से संबंधित है। {stock} यूनिट {stock_as_of} के distributor snapshot में दर्ज हैं ({stock_age_days} दिन पुराने); यह live availability नहीं है। क्या इसे भी देखना चाहेंगे?",
    "help": "आप उत्पाद और पैक, मात्रा, स्टॉक, ऑर्डर बदलने, शिकायत, कॉलबैक या मानव प्रतिनिधि के बारे में बता सकते हैं।",
    "finished": "यह कॉल डेमो समाप्त हो गया है। नया कॉल शुरू करने के लिए नया रिटेलर चुनें।",
    "dnc_block": "इस आउटलेट पर Do Not Call फ़्लैग है। कॉल शुरू नहीं की गई।",
}

@dataclass
class CallSession:
    call_id: str
    retailer_id: str
    language: str
    verified: bool = False
    active: bool = True
    items: dict[str, int] = field(default_factory=dict)
    awaiting_confirmation: bool = False
    awaiting_quantity_for: str | None = None
    awaiting_sku_candidates: list[str] = field(default_factory=list)
    last_sku: str | None = None
    transcript: list[dict[str, str]] = field(default_factory=list)
    order_id: str | None = None
    awaiting_cross_sell: str | None = None
    cross_sell_suggested: bool = False
    pending_available_qty: int | None = None
    pending_sku_quantity: int | None = None
    pending_sku_is_box: bool = False
    awaiting_recommendation: str | None = None
    recommendation_suggested: bool = False
    handoff_pending: bool = False
    last_activity_monotonic: float = field(default_factory=monotonic)

class AgentEngine:
    # Keep in-process demo state bounded. Production uses an external durable
    # session store; this TTL is a safety net for the single-process prototype.
    ACTIVE_SESSION_IDLE_TTL_SECONDS = 30 * 60
    CLOSED_SESSION_TTL_SECONDS = 5 * 60
    MAX_TRANSCRIPT_MESSAGES = 80

    def __init__(self, data: Dataset, store: Store):
        self.data, self.store = data, store
        self.sessions: dict[str, CallSession] = {}
        self._session_locks: dict[str, RLock] = {}
        self._session_locks_guard = Lock()
        self._session_expiry_heap: list[tuple[float, str, float]] = []
        self.realizer = LanguageRealizer()
        self.intent_parser = LocalIntentParser(data)
        self.nlu_failures = 0
        self.nlu_fallbacks = 0

    def start_call(self, retailer_id: str) -> dict[str, Any]:
        self._prune_sessions()
        retailer = self.data.retailer(retailer_id)
        if not retailer:
            raise KeyError(retailer_id)
        pref = self.data.preference(retailer_id) or {}
        dnc_source = str(pref.get("Do_Not_Call_Flag", "No")).casefold() in {"yes", "true", "1"}
        if self.store.is_dnc(retailer_id, dnc_source):
            return {"eligible": False, "reason": "do_not_call", "message": HINDI["dnc_block"] if retailer["Preferred_Language"] == "Hindi" else "This outlet is marked Do Not Call. No call was started."}
        lang = str(pref.get("Preferred_Language") or retailer.get("Preferred_Language") or "English")
        call_id = str(uuid.uuid4())
        session = CallSession(call_id=call_id, retailer_id=retailer_id, language=lang)
        with self._session_locks_guard:
            self.sessions[call_id] = session
            self._session_locks[call_id] = RLock()
            self._push_session_expiry(session)
        name = retailer["Retailer_Name"]
        greeting = self._say(session, "hello", name=name)
        self._record(session, "agent", greeting)
        # No purchase data is exposed to the conversation until the answering party is verified.
        safe_retailer = {k: retailer[k] for k in ("Retailer_ID", "Retailer_Name", "City", "State", "Preferred_Language", "Outlet_Type", "Retailer_Segment", "Distributor_ID")}
        context_meta = self.data.context(retailer_id)
        return {
            "eligible": True, "call_id": call_id, "retailer": safe_retailer,
            "language": lang, "language_code": LANGUAGES.get(lang, "en-IN"),
            "message": greeting, "simulation_only": True,
            "inventory_snapshot_date": context_meta["inventory_snapshot_date"],
            "inventory_snapshot_age_days": context_meta["inventory_snapshot_age_days"],
            "inventory_snapshot_fresh": context_meta["inventory_snapshot_fresh"],
        }

    def _session_ttl(self, session: CallSession) -> int:
        return self.ACTIVE_SESSION_IDLE_TTL_SECONDS if session.active else self.CLOSED_SESSION_TTL_SECONDS

    def _push_session_expiry(self, session: CallSession) -> None:
        # Heap entries are versioned by the activity timestamp. Old entries
        # become harmless stale entries when a session receives another turn.
        heapq.heappush(
            self._session_expiry_heap,
            (session.last_activity_monotonic + self._session_ttl(session),
             session.call_id, session.last_activity_monotonic),
        )
        if len(self._session_expiry_heap) > max(1024, 2 * len(self.sessions) + 128):
            self._session_expiry_heap = [
                (item.last_activity_monotonic + self._session_ttl(item), item.call_id, item.last_activity_monotonic)
                for item in self.sessions.values()
            ]
            heapq.heapify(self._session_expiry_heap)

    @contextmanager
    def _locked_session(self, call_id: str) -> Iterator[CallSession]:
        # Never wait for a per-call lock while holding the registry guard.
        # A request already holding the call lock must be able to publish its
        # updated expiry without deadlocking behind a second waiting request.
        with self._session_locks_guard:
            session = self.sessions.get(call_id)
            lock = self._session_locks.get(call_id)
            if session is None or lock is None:
                raise KeyError(call_id)

        lock.acquire()
        registered = False
        try:
            with self._session_locks_guard:
                registered = (
                    self.sessions.get(call_id) is session
                    and self._session_locks.get(call_id) is lock
                )
            if not registered:
                raise KeyError(call_id)
            session.last_activity_monotonic = monotonic()
            yield session
        finally:
            # Write the activity version before releasing the call lock. A
            # concurrent pruner will then see the old heap entry as stale.
            session.last_activity_monotonic = monotonic()
            lock.release()
            if registered:
                with self._session_locks_guard:
                    if self.sessions.get(call_id) is session:
                        self._push_session_expiry(session)

    def _prune_sessions(self) -> int:
        """Expire only due sessions using a min-heap, not an O(active calls) scan."""
        now = monotonic()
        removed = 0
        with self._session_locks_guard:
            while self._session_expiry_heap and self._session_expiry_heap[0][0] <= now:
                _, call_id, activity = heapq.heappop(self._session_expiry_heap)
                session = self.sessions.get(call_id)
                if session is None or session.last_activity_monotonic != activity:
                    continue  # stale expiry event; a newer turn rescheduled it
                if now - activity <= self._session_ttl(session):
                    continue
                lock = self._session_locks.get(call_id)
                if lock is None:
                    continue
                if not lock.acquire(blocking=False):
                    # A long-running request still owns this session. Retry
                    # after a short delay; its exit will publish a fresh event.
                    heapq.heappush(self._session_expiry_heap, (now + 1.0, call_id, activity))
                    continue
                try:
                    if self.sessions.get(call_id) is session and session.last_activity_monotonic == activity:
                        self.sessions.pop(call_id, None)
                        self._session_locks.pop(call_id, None)
                        removed += 1
                finally:
                    lock.release()
        return removed

    def end_call(self, call_id: str) -> dict[str, Any]:
        """Close a role-play session and discard any unsubmitted draft safely."""
        with self._locked_session(call_id) as session:
            discarded_lines = len(session.items)
            session.items.clear()
            session.awaiting_confirmation = False
            session.awaiting_quantity_for = None
            session.awaiting_sku_candidates.clear()
            session.awaiting_cross_sell = None
            session.awaiting_recommendation = None
            session.pending_available_qty = None
            session.active = False
            return {
                "call_id": call_id,
                "ended": True,
                "discarded_unsubmitted_lines": discarded_lines,
                "order_created": False,
                "state": self._state(session),
            }

    def set_language(self, call_id: str, language: str) -> dict[str, Any]:
        if language not in LANGUAGES:
            raise ValueError("Unsupported language")
        with self._locked_session(call_id) as session:
            session.language = language
            return {"language": language, "language_code": LANGUAGES[language]}

    def respond(self, call_id: str, message: str, confidence: float = 1.0) -> dict[str, Any]:
        with self._locked_session(call_id):
            return self._respond_locked(call_id, message, confidence)

    def _respond_locked(self, call_id: str, message: str, confidence: float = 1.0) -> dict[str, Any]:
        session = self._session(call_id)
        clean = str(message or "").strip()
        if not clean:
            return {"message": self._say(session, "clarify"), "state": self._state(session)}
        self._record(session, "retailer", clean)
        low = self._norm(clean)
        # A stop-contact request is honoured even before identity verification and
        # even when ASR confidence is low: opting out must not require disclosure.
        if self._is_dnc_request(low):
            self.store.set_dnc(session.retailer_id)
            session.active = False
            reply = self._say(session, "dnc")
            self._record(session, "agent", reply)
            return {"message": reply, "state": self._state(session)}
        if confidence < 0.62:
            reply = self._say(session, "clarify")
            self._record(session, "agent", reply)
            return {"message": reply, "state": self._state(session), "needs_repetition": True}
        self._detect_language(session, clean)

        if session.handoff_pending:
            reply = "Your request is with a human sales representative. I will not continue the automated order conversation."
            self._record(session, "agent", reply)
            return {"message": reply, "state": self._state(session)}
        if not session.active:
            reply = self._say(session, "finished")
            return {"message": reply, "state": self._state(session)}
        if not session.verified:
            if self._is_wrong_person(low):
                session.active = False
                reply = self._say(session, "wrong")
            elif self._is_busy(low):
                window = self._extract_callback_window(clean)
                callback = {
                    "callback_id": str(uuid.uuid4()), "retailer_id": session.retailer_id,
                    "requested_window": window, "status": "PENDING_HUMAN_SCHEDULING",
                    "created_at": Store.now(),
                }
                self.store.add_callback(callback)
                session.active = False
                reply = self._say(session, "callback", window=window)
            elif self._is_identity_affirmative(low):
                session.verified = True
                context = self.data.context(session.retailer_id)
                rec = next((x for x in context["recommendations"] if int(x.get("Available_Stock_Units", 0)) > 0), None)
                if rec and not session.recommendation_suggested:
                    session.recommendation_suggested = True
                    session.awaiting_recommendation = rec["SKU_ID"]
                    reply = self._say(
                        session, "verified_recommendation",
                        name=self.data.retailer(session.retailer_id)["Retailer_Name"],
                        cycle=int(context["preferences"]["Purchase_Frequency_Days"]),
                        product=f"{rec['Product_Name']} {rec['Pack_Size']}",
                        stock=int(rec["Available_Stock_Units"]),
                        stock_as_of=context["inventory_snapshot_date"],
                        stock_age_days=context["inventory_snapshot_age_days"],
                        qty=int(rec["Suggested_Units"]),
                    )
                else:
                    reply = self._say(session, "verified")
            else:
                name = self.data.retailer(session.retailer_id)["Retailer_Name"]
                reply = self._say(session, "hello", name=name)
            self._record(session, "agent", reply)
            response = {"message": reply, "state": self._state(session)}
            if session.verified:
                response["context"] = self.data.context(session.retailer_id)
            return response

        # A local pretrained model may classify genuinely unfamiliar utterances.
        # It only emits typed intent/slots; all prices, stock, MOQ, identity, DNC,
        # order-state and confirmation remain deterministic application controls.
        semantic = self._semantic_parse_if_needed(session, clean, low)

        # Consent and safety controls take precedence over order intent.
        if self._is_human_request(low):
            self.store.add_escalation(self._escalation(session, "human_request", clean))
            session.handoff_pending = True
            session.active = False
            reply = self._say(session, "human")
        elif self._is_complaint(low):
            self.store.add_escalation(self._escalation(session, "previous_order_complaint", clean))
            session.handoff_pending = True
            session.active = False
            reply = self._say(session, "complaint")
        elif self._is_busy(low):
            window = self._extract_callback_window(clean)
            callback = {"callback_id": str(uuid.uuid4()), "retailer_id": session.retailer_id, "requested_window": window, "status": "PENDING_HUMAN_SCHEDULING", "created_at": Store.now()}
            self.store.add_callback(callback)
            session.active = False
            reply = self._say(session, "callback", window=window)
        elif self._is_competitor_insight(low):
            self.store.add_insight({"insight_id": str(uuid.uuid4()), "retailer_id": session.retailer_id, "detail": clean, "created_at": Store.now()})
            reply = self._say(session, "insight")
        elif self._is_discount(low):
            reply = self._say(session, "discount")
        elif semantic:
            semantic_reply = self._apply_semantic_intent(session, clean, semantic)
            if semantic_reply is not None:
                reply = semantic_reply
            else:
                reply = self._handle_product_or_question(session, clean, low)
        elif session.awaiting_recommendation and self._contains_explicit_product_reference(low):
            # A product/pack/SKU mention is a new, explicit request. Do not
            # consume its pack-size number as acceptance of the proactive SKU.
            session.awaiting_recommendation = None
            if any(term in low for term in ("price", "rate", "mrp", "how much", "stock", "available", "inventory")):
                reply = self._handle_product_or_question(session, clean, low)
            else:
                reply = self._order_intent(session, clean)
        elif session.awaiting_recommendation and self._is_yes(low):
            sku = session.awaiting_recommendation
            session.awaiting_recommendation = None
            session.awaiting_quantity_for = sku
            reply = self._say(session, "ask_quantity")
        elif session.awaiting_recommendation and self._has_explicit_quantity(low):
            sku = session.awaiting_recommendation
            session.awaiting_recommendation = None
            session.awaiting_quantity_for = sku
            reply = self._resolve_pending_quantity(session, clean)
        elif session.awaiting_recommendation and self._is_no(low):
            session.awaiting_recommendation = None
            reply = self._say(session, "recommendation_no")
        elif session.awaiting_quantity_for and session.pending_available_qty and self._is_yes(low):
            sku, qty = session.awaiting_quantity_for, session.pending_available_qty
            session.awaiting_quantity_for, session.pending_available_qty = None, None
            reply = self._add_line(session, self.data.product(sku), qty)
        elif session.awaiting_quantity_for and session.pending_available_qty and self._has_explicit_quantity(low):
            # A spoken quantity supersedes the offered available quantity; re-run
            # stock/MOQ validation instead of silently choosing the snapshot cap.
            reply = self._resolve_pending_quantity(session, clean)
        elif session.awaiting_cross_sell and self._is_yes(low):
            sku = session.awaiting_cross_sell
            session.awaiting_cross_sell = None
            session.awaiting_quantity_for = sku
            reply = self._say(session, "ask_quantity")
        elif session.awaiting_cross_sell and self._is_no(low):
            session.awaiting_cross_sell = None
            reply = "Of course. I will not add that suggestion. Your existing draft remains unchanged."
        elif session.awaiting_cross_sell and self._has_explicit_quantity(low):
            sku = session.awaiting_cross_sell
            session.awaiting_cross_sell = None
            session.awaiting_quantity_for = sku
            reply = self._resolve_pending_quantity(session, clean)
        elif session.awaiting_quantity_for and self._is_no(low):
            session.awaiting_quantity_for = None
            reply = "No problem. I have not added that product. We can continue with another item or review the current draft."
        elif session.awaiting_confirmation and self._is_order_edit(low):
            # Any edit invalidates the prior read-back. The revised basket must be
            # reviewed and confirmed again; it can never inherit the old consent.
            session.awaiting_confirmation = False
            reply = self._handle_product_or_question(session, clean, low)
        elif session.awaiting_confirmation and self._is_no(low):
            session.awaiting_confirmation = False
            reply = self._say(session, "not_confirmed")
        elif self._is_not_interested(low):
            if session.items:
                reply = "Understood. I will not add anything else. You can review the current draft or end the call; no order is submitted without your confirmation."
            else:
                session.active = False
                reply = self._say(session, "refuse")
        elif session.awaiting_confirmation and self._is_yes(low):
            reply = self._confirm(session)
        elif session.awaiting_sku_candidates:
            reply = self._resolve_pending_sku(session, clean)
        elif session.awaiting_quantity_for:
            reply = self._resolve_pending_quantity(session, clean)
        else:
            reply = self._handle_product_or_question(session, clean, low)

        self._record(session, "agent", reply)
        return {"message": reply, "state": self._state(session), "order_preview": self._preview(session) if session.items else None}

    def _semantic_parse_if_needed(self, session: CallSession, text: str, low: str) -> dict[str, Any] | None:
        """Use local NLU only for an otherwise unclassified utterance.

        Never invoke the model for DNC, identity, read-back confirmation, pending
        numeric slots, or cases already handled by deterministic rules.
        """
        if not self.intent_parser.enabled or not session.verified:
            return None
        if session.awaiting_confirmation or session.awaiting_quantity_for or session.awaiting_sku_candidates:
            return None
        if session.awaiting_cross_sell:
            return None
        deterministic_markers = (
            "price", "rate", "mrp", "stock", "available", "inventory", "order", "chahiye",
            "bhej", "send", "add", "piece", "pieces", "pack", "litre", "liter", "ml", "gram",
            "box", "boxes", "busy", "call later", "tomorrow", "complaint", "wrong order",
            "human", "representative", "discount", "competitor", "promotion", "not interested",
            "not now", "do not call", "stop calling", "yes", "no", "confirm", "cancel", "dozen",
        )
        if any(marker in low for marker in deterministic_markers):
            return None
        try:
            parsed = self.intent_parser.parse(text, session.language)
        except Exception:
            self.nlu_failures += 1
            self.nlu_fallbacks += 1
            return None
        if not parsed or float(parsed.get("confidence", 0)) < self.intent_parser.confidence_threshold:
            self.nlu_fallbacks += 1
            return None
        return parsed

    def _apply_semantic_intent(self, session: CallSession, utterance: str, parsed: dict[str, Any]) -> str | None:
        """Apply typed model extraction through deterministic business controls.

        Returns None for confirm_order by design: a generated intent is never consent.
        """
        intent = parsed.get("intent")
        if intent == "confirm_order":
            return None
        if intent == "human_handoff":
            self.store.add_escalation(self._escalation(session, "human_request_nlu", utterance))
            session.handoff_pending = True
            session.active = False
            return self._say(session, "human")
        if intent == "complaint":
            self.store.add_escalation(self._escalation(session, "complaint_nlu", utterance))
            session.handoff_pending = True
            session.active = False
            return self._say(session, "complaint")
        if intent == "callback":
            window = self._extract_callback_window(utterance)
            self.store.add_callback({
                "callback_id": str(uuid.uuid4()), "retailer_id": session.retailer_id,
                "requested_window": window, "status": "PENDING_HUMAN_SCHEDULING",
                "created_at": Store.now(),
            })
            session.active = False
            return self._say(session, "callback", window=window)
        if intent == "discount":
            return self._say(session, "discount")
        if intent == "competitor_insight":
            self.store.add_insight({
                "insight_id": str(uuid.uuid4()), "retailer_id": session.retailer_id,
                "detail": utterance, "created_at": Store.now(),
            })
            return self._say(session, "insight")
        if intent == "decline":
            if session.items:
                return "Understood. I will not add anything else. Your existing draft remains unchanged."
            session.active = False
            return self._say(session, "refuse")

        sku_id = parsed.get("sku_id")
        product = self.data.product(sku_id) if sku_id else None
        if intent in {"order", "price_query", "stock_query", "product_info", "quantity_change"} and not product:
            return self._say(session, "ask_product")
        if not product:
            return None
        if session.awaiting_recommendation and session.awaiting_recommendation != sku_id:
            session.awaiting_recommendation = None
        if session.awaiting_quantity_for and session.awaiting_quantity_for != sku_id:
            session.awaiting_quantity_for = None
        if intent == "price_query":
            return (f"{product['Product_Name']} {product['Pack_Size']}: MRP ₹{product['MRP_INR']}; "
                    f"illustrative distributor billing price ₹{product['Distributor_Billing_Price_INR']} per {product['Selling_Unit']}. "
                    "The order value uses distributor billing price, not MRP.")
        if intent == "stock_query":
            retailer = self.data.retailer(session.retailer_id)
            stock = self.data.stock(retailer["Distributor_ID"], sku_id)
            available = int(stock["Available_Stock_Units"]) if stock else 0
            dated = stock.get("Last_Updated", "unknown date") if stock else "unknown date"
            return (f"For {product['Product_Name']} {product['Pack_Size']}, mapped distributor "
                    f"{retailer['Distributor_ID']} shows {available} sellable units as of {dated}. "
                    "This is a snapshot, not a live stock reservation.")
        if intent in {"order", "quantity_change"}:
            quantity = parsed.get("quantity")
            unit = parsed.get("quantity_unit", "unknown")
            if unit == "boxes":
                return self._say(session, "boxes")
            if quantity is None:
                session.awaiting_quantity_for = sku_id
                return self._say(session, "ask_quantity")
            # If deterministic extraction finds a competing numeric interpretation,
            # prefer clarification over a model-selected quantity.
            literal_qty, is_box = self._parse_quantity(utterance, product)
            if is_box or (literal_qty is not None and literal_qty != int(quantity)):
                return self._say(session, "quantity_clarify")
            return self._add_line(session, product, int(quantity))
        return f"{product['Product_Name']} {product['Pack_Size']} is in the supplied catalogue. I can check its listed price or distributor snapshot, or add a quantity to the draft."

    def recommend(self, retailer_id: str) -> dict[str, Any]:
        return self.data.context(retailer_id)

    def _session(self, call_id: str) -> CallSession:
        session = self.sessions.get(call_id)
        if not session:
            raise KeyError(call_id)
        return session

    @staticmethod
    def _norm(value: str) -> str:
        value = value.casefold().replace("₹", " ")
        value = re.sub(r"[’']", "'", value)
        value = re.sub(r"[^\w\s.-]", " ", value, flags=re.UNICODE)
        return re.sub(r"\s+", " ", value).strip()

    def _record(self, s: CallSession, role: str, content: str) -> None:
        s.transcript.append({"role": role, "content": content, "at": Store.now()})
        if len(s.transcript) > self.MAX_TRANSCRIPT_MESSAGES:
            del s.transcript[:-self.MAX_TRANSCRIPT_MESSAGES]

    def _detect_language(self, s: CallSession, text: str) -> None:
        """Detect a script switch or an explicit spoken language preference."""
        explicit = {
            "Hindi": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?hindi\b|\bhindi\s+(?:please|now)\b",
            "English": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?english\b|\benglish\s+(?:please|now)\b",
            "Tamil": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?tamil\b|\btamil\s+(?:please|now)\b",
            "Gujarati": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?gujarati\b",
            "Marathi": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?marathi\b",
            "Telugu": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?telugu\b",
            "Kannada": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?kannada\b",
            "Malayalam": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?malayalam\b",
            "Bengali": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?bengali\b",
            "Odia": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?odia\b",
            "Assamese": r"\b(?:speak|switch|change|talk|in)\s+(?:to\s+)?assamese\b",
        }
        low = text.casefold()
        for language, pattern in explicit.items():
            if re.search(pattern, low):
                s.language = language
                return
        script_patterns = [
            ("Tamil", r"[\u0B80-\u0BFF]"),
            ("Hindi", r"[\u0900-\u097F]"),
            ("Gujarati", r"[\u0A80-\u0AFF]"),
            ("Odia", r"[\u0B00-\u0B7F]"),
            ("Telugu", r"[\u0C00-\u0C7F]"),
            ("Kannada", r"[\u0C80-\u0CFF]"),
            ("Malayalam", r"[\u0D00-\u0D7F]"),
            ("Bengali", r"[\u0980-\u09FF]"),
        ]
        for language, pattern in script_patterns:
            if re.search(pattern, text):
                # Hindi and Marathi share Devanagari. Preserve a retailer's
                # configured Marathi preference rather than silently switching
                # to Hindi on every Devanagari utterance.
                if language == "Hindi" and s.language == "Marathi":
                    return
                s.language = language
                return
        if re.search(r"\b(please|how much|order|pieces|stock|send|available|thank you|confirm)\b", low):
            s.language = "English"

    def _say(self, s: CallSession, key: str, **kwargs) -> str:
        if s.language == "Hindi" and key in HINDI:
            try: return HINDI[key].format(**kwargs)
            except KeyError: pass
        fallback = {
            "hello": "Hello {name}. This is Marico's sales assistant. Am I speaking with {name}?",
            "verified": "Thank you. I can use your purchase history and your distributor's stock snapshot to help. What would you like to replenish?",
            "verified_recommendation": "Thanks {name}. {product} may be due based on your usual purchase cycle. The mapped distributor's snapshot dated {stock_as_of} lists {stock} units and is {stock_age_days} days old; it is not a live stock check or reservation. Would you like to consider it? Suggested starting quantity: {qty} units; you choose the final amount.",
            "recommendation_no": "No problem. I will not add that suggestion. Is another product running low?",
            "ask_product": "Which Marico product and pack size would you like?",
            "ask_quantity": "How many sellable units or packs would you like?",
            "ambiguous": "I found more than one matching SKU. Which pack do you mean: {choices}?",
            "quantity_clarify": "Please confirm the quantity as a whole number of sellable pieces or packs.",
            "boxes": "The dataset does not define units per box. I will not guess. Please tell me the number of sellable pieces/packs.",
            "stock": "The mapped distributor has {available} units available; you requested {requested}. Would you like {available}, or a different quantity?",
            "out": "That SKU is currently out of stock at this distributor. {alternative} is an in-stock alternative. Would you like to consider it?",
            "added": "Added {qty} {unit} of {product}. Your draft now has {total} SKU line(s).",
            "summary": "Please review: {summary}. Estimated distributor billing value: ₹{value:,.0f}. Stock was checked against the supplied snapshot dated {stock_as_of} ({stock_age_days} days old); no live stock reservation has been made. Shall I record this demo order?",
            "confirmed": "Thank you. Demo order {order_id} has been recorded. It has not been sent to a live distributor ERP.",
            "not_confirmed": "No order has been placed. You can change the quantities or end the call.",
            "callback": "Understood. I will not push an order. Your callback request has been recorded for: {window}.",
            "human": "Of course. I have recorded a request for a human sales representative to follow up.",
            "complaint": "I'm sorry about that. I have recorded the delivery complaint for human follow-up.",
            "discount": "I cannot promise an unauthorised discount. I can only quote the illustrative distributor billing price in the supplied catalogue.",
            "dnc": "Understood. This outlet has been marked Do Not Call in the demo system.",
            "wrong": "Understood. I will not share any retailer or purchase information with the person answering. Thank you.",
            "refuse": "No problem. I will not create an order. Thank you for your time.",
            "clarify": "Sorry, I could not confidently identify the SKU or quantity. Please repeat that.",
            "insight": "Understood. I will not create an order. I have recorded the competitor-promotion insight.",
            "cross_sell": "One relevant suggestion: {product} matches your past purchase pattern. The mapped distributor snapshot dated {stock_as_of} lists {stock} units ({stock_age_days} days old); this is not live availability. Would you like to consider it?",
            "help": "You can ask about products, pack sizes, quantity, stock, order changes, callbacks, complaints, or a human representative.",
            "finished": "This demo call has ended. Start a new call to continue.",
            "dnc_block": "This outlet is marked Do Not Call. The call was not started.",
        }
        base = fallback.get(key, "How can I help with your Marico order?").format(**kwargs)
        if s.language not in {"Hindi", "English"}:
            # The local multilingual model may translate these trusted response
            # templates. Locked catalogue/price/quantity tokens are restored
            # after generation; failure falls back to the optional API adapter
            # and finally to the English text without inventing business facts.
            local_translate = getattr(self.intent_parser, "translate_text", None)
            try:
                translated = local_translate(base, s.language) if callable(local_translate) else None
            except Exception:
                self.nlu_failures += 1
                self.nlu_fallbacks += 1
                translated = None
            if translated:
                return translated
            return self.realizer.translate(base, s.language)
        return base

    @staticmethod
    def _is_yes(low: str) -> bool:
        value = low.strip()
        if value in YES:
            return True
        return bool(re.fullmatch(
            r"(?:yes|yeah|yep|yup|haan|ha|ji)\s+(?:(?:please)\s+)?"
            r"(?:confirm(?:ed)?(?:\s+the\s+order)?|place\s+(?:the\s+)?order|"
            r"go\s+ahead(?:\s+please)?|proceed)(?:\s+please)?",
            value,
        ))

    @staticmethod
    def _is_identity_affirmative(low: str) -> bool:
        # Identity proof is intentionally narrower than order confirmation.
        # Phrases such as "place the order" must never unlock private history.
        value = low.strip()
        return value in {
            "yes", "yeah", "yep", "yup", "haan", "ha", "ji", "हाँ", "हां",
            "yes please", "yes speaking", "yes this is the retailer",
            "yes this is the owner", "yes this is", "haan main", "haan ji main",
            "ji bol raha hu", "ji bol rahi hu", "जी हाँ", "बिल्कुल",
        }

    @staticmethod
    def _is_no(low: str) -> bool:
        value = low.strip()
        if value in NO:
            return True
        return bool(re.fullmatch(r"(?:no|nope|nahi|nahin)\s+(?:please|thanks|thank you|not this time|not today)", value))

    @staticmethod
    def _is_dnc_request(low: str) -> bool:
        # Avoid a false opt-out for the negated phrase "don't stop calling".
        if re.search(r"\b(?:do not|don't|dont)\s+stop\s+calling\b", low):
            return False
        phrases = (
            "do not call", "don't call", "dont call", "stop calling", "no more calls",
            "remove me", "remove my number", "take me off", "opt out", "opt-out",
            "never call again", "i don't want calls", "i do not want calls",
            "dobara call mat", "phone mat", "call mat", "mujhe call mat",
            "आगे कॉल मत", "कॉल मत करना",
        )
        return any(term in low for term in phrases)

    @staticmethod
    def _has_explicit_quantity(low: str) -> bool:
        """Detect a sellable quantity, not digits belonging to pack sizes/SKUs."""
        candidate = re.sub(r"\bP\d{3}\b", " ", low, flags=re.I)
        candidate = re.sub(r"\b\d+\s*(?:ml|g|kg|litres?|liters?|ltr|l)\b", " ", candidate, flags=re.I)
        quantity_words = (
            "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
            "thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
            "thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|dozen|darjan|"
            "ek|do|teen|tin|char|chaar|paanch|panch|chhe|cheh|saat|aath|nau|das|"
            "gyarah|barah|terah|chaudah|pandrah|solah|satrah|atharah|unnees|bees"
        )
        return bool(re.search(r"\b\d+\b", candidate) or re.search(rf"\b(?:{quantity_words})\b", candidate))

    def _contains_explicit_product_reference(self, low: str) -> bool:
        """Recognise explicit catalogue intent before interpreting a spoken number."""
        if re.search(r"\bP\d{3}\b", low, re.I):
            return True
        catalogue_terms = (
            "parachute", "saffola", "livon", "set wet", "nihar", "coconut oil",
            "hair oil", "saffola gold", "oats", "serum", "hair gel", "deodorant",
            "honey", "peanut butter", "small bottle", "small pack",
        )
        if any(term in low for term in catalogue_terms):
            return True
        return any(self._norm(str(p["Product_Name"])) in low for p in self.data.products.to_dict("records"))

    @staticmethod
    def _is_order_edit(low: str) -> bool:
        return bool(re.search(
            r"\b(?:change|make it|make that|instead|actually|update|revise|set it|quantity|badal|replace)\b",
            low,
        ))

    @staticmethod
    def _is_wrong_person(low: str) -> bool:
        return any(x in low for x in [
            "wrong person", "wrong number", "not this person", "not the retailer",
            "not the owner", "not me", "i am not the retailer", "i am not the owner",
            "yeh main nahi", "main nahi hu",
        ])

    @staticmethod
    def _is_human_request(low: str) -> bool:
        return any(x in low for x in ["human", "representative", "sales person", "sales rep", "manager", "person se baat", "aadmi se", "insaan se"])

    @staticmethod
    def _is_complaint(low: str) -> bool:
        return any(x in low for x in [
            "complaint", "wrong order", "incorrect order", "short delivery", "damaged",
            "missing item", "missing pieces", "wrong quantity", "quantity was wrong",
            "galat order", "kam quantity", "quantity galat", "pichla order galat",
            "last order was wrong", "last order arrived",
        ])

    @staticmethod
    def _is_busy(low: str) -> bool:
        return any(x in low for x in [
            "busy", "call later", "call me after", "call me tomorrow", "call tomorrow",
            "baad mein", "baad me", "abhi time nahi", "after 5", "after five",
        ])

    @staticmethod
    def _is_discount(low: str) -> bool:
        return any(x in low for x in ["discount", "extra off", "kam rate", "rate kam", "chhoot"])

    @staticmethod
    def _is_not_interested(low: str) -> bool:
        return low in {"no", "nahi", "nahin", "not interested", "no order", "nothing today", "abhi nahi", "not now", "not today"} or "not interested" in low

    @staticmethod
    def _is_competitor_insight(low: str) -> bool:
        return any(x in low for x in ["competitor", "other brand", "promotion", "offer from", "scheme from", "competitor promotion"])

    @staticmethod
    def _extract_callback_window(text: str) -> str:
        match = re.search(r"(?:after|at|around)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)", text, re.I)
        if match: return match.group(1).strip()
        low = text.casefold()
        for label, patterns in {
            "tomorrow morning": ("tomorrow morning", "kal subah"),
            "tomorrow afternoon": ("tomorrow afternoon",),
            "tomorrow evening": ("tomorrow evening",),
            "tomorrow": ("tomorrow", "kal"),
            "morning": ("morning", "subah"),
            "afternoon": ("afternoon",),
            "evening": ("evening", "shaam"),
        }.items():
            if any(pattern in low for pattern in patterns):
                return f"{label} (requires human scheduling)"
        return "retailer-requested time (requires human scheduling)"

    def _escalation(self, s: CallSession, reason: str, detail: str) -> dict[str, Any]:
        return {"escalation_id": str(uuid.uuid4()), "retailer_id": s.retailer_id, "reason": reason, "detail": detail, "status": "OPEN", "created_at": Store.now()}

    def _handle_product_or_question(self, s: CallSession, message: str, low: str) -> str:
        products = self._match_products(s, message)
        if any(x in low for x in ["price", "rate", "mrp", "kitne ka", "how much", "billing price"]):
            if len(products) == 1:
                p = products[0]
                return (f"{p['Product_Name']} {p['Pack_Size']}: MRP ₹{p['MRP_INR']}; illustrative distributor billing price ₹{p['Distributor_Billing_Price_INR']} per {p['Selling_Unit']}. "
                        "The order value uses the distributor billing price, not MRP.")
            if len(products) > 1:
                return self._say(s, "ambiguous", choices=", ".join(f"{p['Product_Name']} {p['Pack_Size']} ({p['SKU_ID']})" for p in products[:5]))
            return self._say(s, "ask_product")
        if any(x in low for x in ["stock", "available", "inventory"]):
            if len(products) == 1:
                r = self.data.retailer(s.retailer_id)
                p = products[0]
                stock = self.data.stock(r['Distributor_ID'], p['SKU_ID'])
                available = int(stock['Available_Stock_Units']) if stock else 0
                return f"For {p['Product_Name']} {p['Pack_Size']}, distributor {r['Distributor_ID']} shows {available} sellable units ({stock['Stock_Status'] if stock else 'Unknown'}). Snapshot: {stock['Last_Updated'] if stock else 'not available'}. This is a snapshot, not live ERP stock."
            return self._say(s, "help")
        if any(x in low for x in ["recommend", "suggest", "what should", "kya lena"]):
            context = self.data.context(s.retailer_id)
            recs = context["recommendations"][:2]
            if recs:
                first = recs[0]
                return self._say(
                    s, "cross_sell", product=f"{first['Product_Name']} {first['Pack_Size']}",
                    stock=int(first["Available_Stock_Units"]),
                    stock_as_of=context["inventory_snapshot_date"] or "unknown date",
                    stock_age_days=context["inventory_snapshot_age_days"] if context["inventory_snapshot_age_days"] is not None else "unknown",
                )
            return self._say(s, "ask_product")
        # Quantity-only revision takes priority over generic "pieces/order" words.
        # A previous read-back is invalidated until the revised basket is read back.
        if s.last_sku and re.search(r"\b(?:make it|change|change to|change quantity|instead|actually|update to|set to|make that|kar do|kar dijiye)\b", low):
            product = self.data.product(s.last_sku)
            qty, is_box = self._parse_quantity(message, product)
            if is_box: return self._say(s, "boxes")
            if qty is None: return self._say(s, "quantity_clarify")
            s.awaiting_confirmation = False
            return self._add_line(s, product, qty)
        if any(x in low for x in ["order", "chahiye", "de do", "bhej do", "bhej dena", "add", "send", "pieces", "piece", "pack", "litre", "ml", "gram", "box", "boxes"]):
            return self._order_intent(s, message)
        # A retailer may accept or ask about a recommended SKU without saying "order".
        if products:
            return self._order_intent(s, message)
        return self._say(s, "help")

    def _match_products(self, s: CallSession, text: str) -> list[dict[str, Any]]:
        q = self._norm(text)
        products = self.data.products.to_dict("records")
        sku_match = re.search(r"\bP\d{3}\b", q.upper())
        if sku_match:
            found = self.data.product(sku_match.group(0))
            return [found] if found else []
        # Explicit brands/product names first; pack size narrows a multi-SKU brand.
        brand_terms = {"parachute": "Parachute", "saffola": "Saffola", "livon": "Livon", "set wet": "Set Wet", "nihar": "Nihar"}
        brands = [brand for token, brand in brand_terms.items() if token in q]
        candidates = [p for p in products if (not brands or p["Brand"] in brands)]
        exact_names = [p["Product_Name"] for p in products if self._norm(p["Product_Name"]) in q]
        if exact_names:
            candidates = [p for p in candidates if p["Product_Name"] in exact_names]
        aliases = {
            "coconut oil": [p for p in products if p["Category"] == "Coconut oil"],
            "hair oil": [p for p in products if p["Category"] == "Coconut oil"],
            "oats": [p for p in products if "Oats" in p["Product_Name"]],
            "gold": [p for p in products if p["Product_Name"] == "Saffola Gold"],
            "serum": [p for p in products if "Serum" in p["Product_Name"]],
            "hair gel": [p for p in products if "Hair Gel" in p["Product_Name"]],
            "deodorant": [p for p in products if "Deodorant" in p["Product_Name"]],
            "honey": [p for p in products if "Honey" in p["Product_Name"]],
            "peanut butter": [p for p in products if "Peanut Butter" in p["Product_Name"]],
        }
        alias_hits = [items for alias, items in aliases.items() if alias in q]
        if alias_hits:
            ids = {p["SKU_ID"] for group in alias_hits for p in group}
            candidates = [p for p in candidates if p["SKU_ID"] in ids] if brands else [p for p in products if p["SKU_ID"] in ids]
        pack_patterns = [
            (r"5\s*(?:litre|liter|l)\b", "5 litre"), (r"1\s*(?:litre|liter|l)\b", "1 litre"),
            (r"500\s*(?:ml|g)\b", None), (r"200\s*ml\b", "200 ml"), (r"100\s*ml\b", "100 ml"),
            (r"50\s*ml\b", "50 ml"), (r"250\s*g\b", "250 g"), (r"500\s*g\b", "500 g"),
            (r"1\s*kg\b", "1 kg"), (r"40\s*g\b", "40 g"), (r"340\s*g\b", "340 g"), (r"150\s*ml\b", "150 ml"), (r"100\s*g\b", "100 g"),
        ]
        for pattern, pack in pack_patterns:
            if re.search(pattern, q):
                if pack:
                    candidates = [p for p in candidates if p["Pack_Size"].casefold() == pack.casefold()]
                else:
                    candidates = [p for p in candidates if p["Pack_Size"].casefold() in {"500 ml", "500 g"}]
                break
        # README rule: unqualified Saffola Gold quantities in litres use the 1-litre SKU.
        if "saffola gold" in q and re.search(r"\b\d+\s*(?:litre|liter|l)\b", q) and not re.search(r"5\s*(?:litre|liter|l)\b", q):
            candidates = [p for p in candidates if p["SKU_ID"] == "P006"]
        # If the retailer says only "small bottle" with a named brand, do not guess.
        if "small bottle" in q or "small pack" in q:
            candidates = [p for p in products if (not brands or p["Brand"] in brands) and p["Category"] == "Coconut oil"]
        # Rank by token overlap, keeping only genuine matches.
        if not brands and not alias_hits:
            query_tokens = set(q.split()) - {"please", "order", "send", "need", "want", "give", "me", "some", "the", "of", "for", "a", "an"}
            scored = []
            for p in products:
                text_value = self._norm(f"{p['Brand']} {p['Product_Name']} {p['Pack_Size']} {p['SKU_ID']}")
                score = len(query_tokens & set(text_value.split())) / max(1, len(query_tokens))
                score = max(score, SequenceMatcher(None, q, text_value).ratio() * 0.35)
                if score > 0.25: scored.append((score, p))
            candidates = [x[1] for x in sorted(scored, key=lambda x: x[0], reverse=True)[:5]]
        return candidates

    def _parse_quantity(self, text: str, product: dict[str, Any] | None = None) -> tuple[int | None, bool]:
        q = self._norm(text)
        if re.search(r"\b(box|boxes|carton|cartons|case|cases|crate|crates|peti|petiya)\b", q):
            return None, True
        if re.search(r"\b\d+\s*(?:-|to|or|से)\s*\d+\b", q):
            return None, False
        if re.search(r"\b(?:half dozen|half a dozen|aadha dozen|aadha darjan)\b", q):
            return 6, False
        if re.search(r"\b(?:dedh dozen|one and a half dozen|one and half dozen)\b", q):
            return 18, False
        dozen_count = re.search(r"\b(\d+)\s*(?:dozen|darjan)\b", q)
        if dozen_count:
            return int(dozen_count.group(1)) * 12, False
        dozen_word_count = {"one": 1, "two": 2, "three": 3}
        dozen_word = re.search(r"\b(one|two|three)\s+(?:dozen|darjan)\b", q)
        if dozen_word:
            return dozen_word_count[dozen_word.group(1)] * 12, False
        if re.search(r"\b(?:dozen|darjan)\b", q):
            return 12, False
        if re.search(r"\b(?:couple|a pair|pair)\b", q):
            return 2, False
        # Cardinal numbers commonly used in retail Hinglish / English.
        ones = {
            "ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "tin": 3, "three": 3,
            "char": 4, "four": 4, "paanch": 5, "panch": 5, "five": 5,
            "chhe": 6, "cheh": 6, "six": 6, "saat": 7, "seven": 7,
            "aath": 8, "eight": 8, "nau": 9, "nine": 9, "das": 10, "ten": 10,
            "gyarah": 11, "eleven": 11, "barah": 12, "twelve": 12,
            "terah": 13, "thirteen": 13, "chaudah": 14, "fourteen": 14,
            "pandrah": 15, "fifteen": 15, "solah": 16, "sixteen": 16,
            "satrah": 17, "seventeen": 17, "atharah": 18, "eighteen": 18,
            "unnees": 19, "nineteen": 19, "bees": 20, "twenty": 20,
        }
        tens = {
            "thirty": 30, "tees": 30, "forty": 40, "chaalis": 40,
            "fifty": 50, "pachaas": 50, "sixty": 60, "saath": 60,
            "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "sau": 100,
        }
        words = re.findall(r"[a-z]+", q)
        for idx, word in enumerate(words):
            if word in tens:
                value = tens[word]
                if idx + 1 < len(words) and words[idx + 1] in ones:
                    value += ones[words[idx + 1]]
                return value, False
            if word in ones:
                # A few / some / handful are intentionally not mapped to a number.
                return ones[word], False
        # Remove pack-size numeric tokens, SKU IDs and unit numerals before reading
        # the remaining quantity. Plural litre spellings are accepted (10 litres).
        cleaned = re.sub(r"\b\d+\s*(?:ml|g|kg|litres?|liters?|ltr|l)\b", " ", q)
        cleaned = re.sub(r"\bP\d{3}\b", " ", cleaned, flags=re.I)
        nums = re.findall(r"\b\d+\b", cleaned)
        if nums:
            value = int(nums[-1])
            return (value, False) if value > 0 else (None, False)
        # Saffola Gold's sellable unit is one 1-litre pack per README.csv.
        if product and product["SKU_ID"] == "P006":
            litre = re.search(r"\b(\d+)\s*(?:litres?|liters?|ltr|l)\b", q)
            if litre:
                return int(litre.group(1)), False
        return None, False

    def _order_intent(self, s: CallSession, message: str) -> str:
        s.awaiting_recommendation = None
        normalized = self._norm(message)
        pack_mentions = re.findall(r"\b\d+\s*(?:ml|g|kg|litres?|liters?|ltr|l)\b", normalized)
        sku_mentions = re.findall(r"\bP\d{3}\b", message.upper())
        joiner_segments = [
            part for part in re.split(r"\s+(?:and|aur|plus|along with)\s+|[,;]", normalized, flags=re.I)
            if part.strip()
        ]
        quantified_segments = sum(self._has_explicit_quantity(part) for part in joiner_segments)
        if len(pack_mentions) > 1 or len(sku_mentions) > 1 or (len(joiner_segments) > 1 and quantified_segments > 1):
            return self._order_multiple_lines(s, message)
        return self._order_intent_single(s, message)

    def _order_multiple_lines(self, s: CallSession, message: str) -> str:
        """Parse and validate every requested line before mutating the draft.

        Unknown, ambiguous, unavailable, duplicate or invalid lines block the
        whole utterance; the agent never silently submits a partial basket.
        """
        segments = [
            part.strip() for part in re.split(r"\s+(?:and|aur|plus|along with)\s+|[,;]", message, flags=re.I)
            if part.strip()
        ]
        parsed: list[tuple[dict[str, Any], int]] = []
        seen_skus: set[str] = set()
        previous: dict[str, Any] | None = None
        retailer = self.data.retailer(s.retailer_id)
        for segment in segments:
            query = segment
            # An omitted brand is acceptable only when the next phrase clearly
            # names a pack-size continuation of the immediately preceding SKU.
            # Never prefix an unknown product phrase with the previous product.
            segment_low = self._norm(segment)
            starts_with_pack = bool(re.match(
                r"^\d+\s*(?:ml|g|kg|litres?|liters?|ltr|l)\b", segment_low, re.I
            ))
            if previous and starts_with_pack and not self._contains_explicit_product_reference(segment_low):
                query = f"{previous['Product_Name']} {query}"
            products = self._match_products(s, query)
            if not products:
                return (
                    "I could not identify every product in that request. I have not changed the draft. "
                    "Please state each product and pack size separately."
                )
            if len(products) > 1:
                s.awaiting_sku_candidates = [p["SKU_ID"] for p in products]
                s.pending_sku_quantity, s.pending_sku_is_box = self._parse_quantity(segment)
                choices = ", ".join(f"{p['Product_Name']} {p['Pack_Size']} ({p['SKU_ID']})" for p in products[:5])
                return self._say(s, "ambiguous", choices=choices)
            product = products[0]
            sku = product["SKU_ID"]
            if sku in seen_skus:
                return f"{product['Product_Name']} {product['Pack_Size']} was mentioned more than once. Please give one combined quantity for that SKU; the draft is unchanged."
            qty, is_box = self._parse_quantity(segment, product)
            if is_box:
                s.awaiting_quantity_for = sku
                return self._say(s, "boxes")
            if qty is None:
                s.awaiting_quantity_for = sku
                return self._say(s, "ask_quantity")
            stock = self.data.stock(retailer["Distributor_ID"], sku)
            available = int(stock["Available_Stock_Units"]) if stock else 0
            if available == 0:
                return self._add_line(s, product, qty)
            if qty > available:
                s.awaiting_quantity_for = sku
                s.pending_available_qty = available
                return self._say(s, "stock", available=available, requested=qty)
            if qty < int(product["MOQ_Units"]):
                s.awaiting_quantity_for = sku
                return f"The minimum order quantity for {product['Product_Name']} is {product['MOQ_Units']} {product['Selling_Unit']}. Please state a valid quantity."
            parsed.append((product, qty))
            seen_skus.add(sku)
            previous = product
        if len(parsed) < 2:
            return (
                "I could not validate a complete multi-product request. No lines were added. "
                "Please state each product, pack and quantity."
            )
        # Revalidate all lines immediately before the atomic in-memory draft update.
        for product, qty in parsed:
            stock = self.data.stock(retailer["Distributor_ID"], product["SKU_ID"])
            available = int(stock["Available_Stock_Units"]) if stock else 0
            if available < qty:
                s.awaiting_quantity_for = product["SKU_ID"]
                s.pending_available_qty = available
                return self._say(s, "stock", available=available, requested=qty)
        for product, qty in parsed:
            s.items[product["SKU_ID"]] = qty
        s.last_sku = parsed[-1][0]["SKU_ID"]
        s.awaiting_confirmation = False
        s.pending_available_qty = None
        summary = "; ".join(f"{p['Product_Name']} {p['Pack_Size']} x {q} {p['Selling_Unit']}" for p, q in parsed)
        offer = self._try_cross_sell(s, parsed[-1][0])
        return f"I have added these lines to the draft: {summary}. Please review the quantities before confirmation." + (" " + offer if offer else "")

    def _order_intent_single(self, s: CallSession, message: str) -> str:
        products = self._match_products(s, message)
        if not products and s.last_sku:
            pack = re.search(r"\b(200\s*ml|500\s*ml|1\s*litre|5\s*litre)\b", self._norm(message))
            if pack:
                last = self.data.product(s.last_sku)
                family = [p for p in self.data.products.to_dict("records") if p["Product_Name"] == last["Product_Name"] and p["Pack_Size"].casefold() == pack.group(1).replace("  ", " ").casefold()]
                products = family
        if not products:
            return self._say(s, "ask_product")
        if len(products) > 1:
            choices = ", ".join(f"{p['Brand']} {p['Pack_Size']} ({p['SKU_ID']})" for p in products[:4])
            s.awaiting_sku_candidates = [p["SKU_ID"] for p in products]
            s.pending_sku_quantity, s.pending_sku_is_box = self._parse_quantity(message)
            return self._say(s, "ambiguous", choices=choices)
        product = products[0]
        s.last_sku = product["SKU_ID"]
        qty, is_box = self._parse_quantity(message, product)
        if is_box:
            s.awaiting_quantity_for = product["SKU_ID"]
            return self._say(s, "boxes")
        if qty is None:
            s.awaiting_quantity_for = product["SKU_ID"]
            return self._say(s, "ask_quantity")
        return self._add_line(s, product, qty)

    def _resolve_pending_sku(self, s: CallSession, message: str) -> str:
        candidates = [self.data.product(x) for x in s.awaiting_sku_candidates]
        q = self._norm(message)
        chosen = None
        for p in candidates:
            pack = self._norm(p["Pack_Size"])
            compact = pack.replace(" ", "")
            if pack in q or compact in q or p["SKU_ID"].casefold() in q:
                chosen = p; break
        if chosen is None:
            return self._say(s, "ambiguous", choices=", ".join(f"{p['Pack_Size']} ({p['SKU_ID']})" for p in candidates))
        s.awaiting_sku_candidates = []
        s.last_sku = chosen["SKU_ID"]
        qty, is_box = self._parse_quantity(message, chosen)
        if s.pending_sku_is_box:
            is_box = True
        if qty is None and s.pending_sku_quantity is not None:
            qty = s.pending_sku_quantity
        s.pending_sku_quantity = None
        s.pending_sku_is_box = False
        if is_box:
            s.awaiting_quantity_for = chosen["SKU_ID"]
            return self._say(s, "boxes")
        if qty is None:
            s.awaiting_quantity_for = chosen["SKU_ID"]
            return self._say(s, "ask_quantity")
        return self._add_line(s, chosen, qty)

    def _resolve_pending_quantity(self, s: CallSession, message: str) -> str:
        product = self.data.product(s.awaiting_quantity_for)
        qty, is_box = self._parse_quantity(message, product)
        if is_box:
            return self._say(s, "boxes")
        if qty is None:
            return self._say(s, "quantity_clarify")
        # Keep the pending SKU until _add_line confirms the MOQ and stock.
        # _add_line clears it only on success; a rejected quantity remains editable.
        return self._add_line(s, product, qty)

    def _add_line(self, s: CallSession, product: dict[str, Any], qty: int) -> str:
        retailer = self.data.retailer(s.retailer_id)
        stock = self.data.stock(retailer["Distributor_ID"], product["SKU_ID"])
        available = int(stock["Available_Stock_Units"]) if stock else 0
        if available == 0:
            s.awaiting_quantity_for = None
            s.pending_available_qty = None
            alts = self.data.products[(self.data.products.Brand == product["Brand"]) & (self.data.products.Category == product["Category"]) & (self.data.products.SKU_ID != product["SKU_ID"])].to_dict("records")
            alt = next((p for p in alts if (self.data.stock(retailer["Distributor_ID"], p["SKU_ID"]) or {}).get("Available_Stock_Units", 0) > 0), None)
            alternative = f"{alt['Product_Name']} {alt['Pack_Size']}" if alt else "No relevant in-stock alternative is available"
            if alt:
                s.awaiting_cross_sell = alt["SKU_ID"]
            return self._say(s, "out", alternative=alternative)
        if qty > available:
            s.awaiting_quantity_for = product["SKU_ID"]
            s.pending_available_qty = available
            return self._say(s, "stock", available=available, requested=qty)
        if qty < int(product["MOQ_Units"]):
            s.awaiting_quantity_for = product["SKU_ID"]
            s.pending_available_qty = None
            return f"The minimum order quantity for {product['Product_Name']} is {product['MOQ_Units']} {product['Selling_Unit']}. Please state a valid quantity."
        # Replace, do not increment, when a retailer revises a SKU quantity.
        s.items[product["SKU_ID"]] = qty
        s.awaiting_confirmation = False
        s.pending_available_qty = None
        s.awaiting_quantity_for = None
        s.last_sku = product["SKU_ID"]
        base = self._say(s, "added", product=f"{product['Product_Name']} {product['Pack_Size']}", qty=qty, unit=product["Selling_Unit"], total=len(s.items))
        offer = self._try_cross_sell(s, product)
        return base + (" " + offer if offer else "")

    def _try_cross_sell(self, s: CallSession, current: dict[str, Any]) -> str | None:
        # Exactly one contextual suggestion; never auto-add it to the order.
        if s.cross_sell_suggested:
            return None
        suggestions = self.data.cross_sell(s.retailer_id)
        for suggestion in suggestions:
            if suggestion["SKU_ID"] != current["SKU_ID"] and suggestion["SKU_ID"] not in s.items:
                s.cross_sell_suggested = True
                s.awaiting_cross_sell = suggestion["SKU_ID"]
                return self._say(
                    s, "cross_sell", product=f"{suggestion['Product_Name']} {suggestion['Pack_Size']}",
                    stock=int(suggestion["Available_Stock_Units"]),
                    stock_as_of=str(suggestion.get("Last_Updated") or "unknown date"),
                    stock_age_days=int(suggestion.get("Inventory_Snapshot_Age_Days") if suggestion.get("Inventory_Snapshot_Age_Days") is not None else -1),
                )
        s.cross_sell_suggested = True
        return None

    def _preview(self, s: CallSession) -> dict[str, Any]:
        retailer = self.data.retailer(s.retailer_id)
        items, total = [], 0.0
        for sku, qty in s.items.items():
            product = self.data.product(sku)
            price = float(product["Distributor_Billing_Price_INR"])
            line_total = price * qty
            total += line_total
            stock = self.data.stock(retailer["Distributor_ID"], sku) or {}
            items.append({
                "sku_id": sku, "brand": product["Brand"],
                "product_name": product["Product_Name"], "pack_size": product["Pack_Size"],
                "quantity": qty, "selling_unit": product["Selling_Unit"],
                "billing_price_inr": price, "line_value_inr": line_total,
                "available_stock_units_at_snapshot": int(stock.get("Available_Stock_Units", 0)),
                "stock_status_at_snapshot": stock.get("Stock_Status", "Unknown"),
                "stock_snapshot_date": stock.get("Last_Updated"),
            })
        summary = "; ".join(f"{x['product_name']} {x['pack_size']} x {x['quantity']}" for x in items)
        context = self.data.context(s.retailer_id)
        return {
            "retailer_id": s.retailer_id,
            "distributor_id": retailer["Distributor_ID"],
            "items": items,
            "order_value_inr": round(total, 2),
            "summary": summary,
            "inventory_snapshot_date": context["inventory_snapshot_date"],
            "inventory_snapshot_age_days": context["inventory_snapshot_age_days"],
            "inventory_snapshot_fresh": context["inventory_snapshot_fresh"],
            "inventory_validation_basis": "SYNTHETIC_DISTRIBUTOR_SNAPSHOT_NOT_LIVE_ERP",
            "live_stock_recheck_required": True,
        }

    def _confirm(self, s: CallSession) -> str:
        preview = self._preview(s)
        if not preview["items"]:
            s.awaiting_confirmation = False
            return self._say(s, "ask_product")
        # Last-line guard: stock may have changed after the draft was created.
        retailer = self.data.retailer(s.retailer_id)
        for line in preview["items"]:
            stock = self.data.stock(retailer["Distributor_ID"], line["sku_id"])
            available = int(stock["Available_Stock_Units"]) if stock else 0
            product = self.data.product(line["sku_id"])
            if available < line["quantity"]:
                s.awaiting_confirmation = False
                s.awaiting_quantity_for = line["sku_id"]
                s.pending_available_qty = available
                return self._say(s, "stock", available=available, requested=line["quantity"])
            if line["quantity"] < int(product["MOQ_Units"]):
                s.awaiting_confirmation = False
                s.awaiting_quantity_for = line["sku_id"]
                return f"The minimum order quantity for {product['Product_Name']} is {product['MOQ_Units']} {product['Selling_Unit']}. Please revise it before confirmation."
        order_id = "DEMO-" + uuid.uuid4().hex[:10].upper()
        order = {
            "order_id": order_id,
            "retailer_id": s.retailer_id,
            "distributor_id": preview["distributor_id"],
            "items": preview["items"],
            "order_value_inr": preview["order_value_inr"],
            "inventory_snapshot_date": preview["inventory_snapshot_date"],
            "inventory_snapshot_age_days": preview["inventory_snapshot_age_days"],
            "inventory_validation_basis": preview["inventory_validation_basis"],
            "live_stock_recheck_required": True,
            "status": "DEMO_CAPTURED",
            "confirmation_status": "EXPLICIT_RETAILER_CONFIRMATION",
            "created_at": Store.now(),
        }
        self.store.save_order(order)
        s.order_id, s.awaiting_confirmation, s.active = order_id, False, False
        return self._say(s, "confirmed", order_id=order_id)

    def request_confirmation(self, call_id: str) -> dict[str, Any]:
        with self._locked_session(call_id):
            return self._request_confirmation_locked(call_id)

    def _request_confirmation_locked(self, call_id: str) -> dict[str, Any]:
        s = self._session(call_id)
        if not s.verified: raise PermissionError("Retailer identity must be verified before order review")
        if s.handoff_pending or not s.active:
            raise PermissionError("This call is closed or handed to a human representative; automated order review is disabled")
        if not s.items: raise ValueError("No valid items in draft order")
        if s.awaiting_quantity_for or s.awaiting_sku_candidates:
            raise ValueError("Resolve the pending SKU or quantity before reviewing the order")
        s.awaiting_cross_sell = None
        s.awaiting_confirmation = True
        preview = self._preview(s)
        reply = self._say(
            s, "summary", summary=preview["summary"], value=preview["order_value_inr"],
            stock_as_of=preview["inventory_snapshot_date"],
            stock_age_days=preview["inventory_snapshot_age_days"],
        )
        self._record(s, "agent", reply)
        return {"message": reply, "order_preview": preview, "state": self._state(s)}

    def _state(self, s: CallSession) -> dict[str, Any]:
        return {"call_id": s.call_id, "retailer_id": s.retailer_id, "language": s.language, "language_code": LANGUAGES.get(s.language, "en-IN"), "verified": s.verified, "active": s.active, "items_count": len(s.items), "awaiting_confirmation": s.awaiting_confirmation, "awaiting_quantity_for": s.awaiting_quantity_for, "awaiting_sku_selection": bool(s.awaiting_sku_candidates), "awaiting_cross_sell": bool(s.awaiting_cross_sell), "pending_available_qty": s.pending_available_qty, "awaiting_recommendation": bool(s.awaiting_recommendation), "handoff_pending": s.handoff_pending, "order_id": s.order_id, "transcript": s.transcript[-80:]}
