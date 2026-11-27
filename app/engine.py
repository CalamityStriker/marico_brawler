from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any
import re
import uuid

from .data import Dataset
from .store import Store
from .llm import LanguageRealizer

YES = {"yes", "yeah", "yep", "haan", "ha", "ji", "हाँ", "हां", "बिल्कुल", "bilkul", "confirm", "confirmed", "place it", "go ahead", "kar dijiye", "kar do", "theek hai"}
NO = {"no", "nope", "nahi", "nahin", "not now", "cancel", "mat kijiye"}
LANGUAGES = {
    "Hindi": "hi-IN", "English": "en-IN", "Tamil": "ta-IN", "Gujarati": "gu-IN",
    "Marathi": "mr-IN", "Telugu": "te-IN", "Kannada": "kn-IN", "Malayalam": "ml-IN",
    "Bengali": "bn-IN", "Odia": "or-IN", "Assamese": "as-IN",
}

HINDI = {
    "hello": "नमस्ते {name} जी। मैं Marico से बोल रहा हूँ। क्या आप {name} जी ही बोल रहे हैं?",
    "verified": "धन्यवाद। आपकी पिछली खरीद और डिस्ट्रीब्यूटर की उपलब्धता देखकर मदद करूँगा। अभी किस उत्पाद की ज़रूरत है?",
    "verified_recommendation": "धन्यवाद {name} जी। पिछली खरीद और आपके {cycle}-दिन के सामान्य ऑर्डर चक्र के आधार पर {product} दोबारा लेने का समय हो सकता है। आपके डिस्ट्रीब्यूटर के पास {stock} यूनिट उपलब्ध हैं। क्या इसे इस बार लेना चाहेंगे? सुझाई गई मात्रा {qty} यूनिट है; अंतिम मात्रा आप तय करेंगे।",
    "recommendation_no": "कोई बात नहीं। मैं इसे ऑर्डर में नहीं जोड़ूँगा। क्या किसी दूसरे उत्पाद की ज़रूरत है?",
    "ask_product": "कौन-सा Marico उत्पाद और कौन-सा पैक चाहिए?",
    "ask_quantity": "कितनी मात्रा चाहिए? कृपया पीस या पैक में बताइए।",
    "ambiguous": "मैं सही SKU चुनना चाहता हूँ। कृपया पैक साइज़ बताइए: {choices}।",
    "quantity_clarify": "मात्रा स्पष्ट नहीं है। कृपया कुल पीस/पैक की संख्या बताइए।",
    "boxes": "इस डेटा में एक बॉक्स में कितने बिक्री योग्य पीस हैं, इसकी जानकारी नहीं है। कृपया पीस में बताइए; मैं अनुमान नहीं लगाऊँगा।",
    "stock": "इस डिस्ट्रीब्यूटर के पास {available} यूनिट उपलब्ध हैं; आपने {requested} माँगे हैं। क्या {available} यूनिट रखें या मात्रा बदलें?",
    "out": "यह उत्पाद अभी डिस्ट्रीब्यूटर के पास उपलब्ध नहीं है। {alternative} उपलब्ध विकल्प है। क्या आप इसे देखना चाहेंगे?",
    "added": "ठीक है, {product} के {qty} {unit} जोड़ दिए हैं। मौजूदा ऑर्डर में कुल {total} आइटम लाइन हैं।",
    "summary": "ऑर्डर का सारांश: {summary}। कुल अनुमानित बिलिंग राशि ₹{value:,.0f} है। क्या मैं इसे डेमो ऑर्डर के रूप में पुष्टि कर दूँ?",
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
    "cross_sell": "एक सुझाव है: {product} आपके पिछले ऑर्डर/पसंद से संबंधित है और उपलब्ध है। क्या इसे भी देखना चाहेंगे?",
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
    awaiting_recommendation: str | None = None
    recommendation_suggested: bool = False

class AgentEngine:
    def __init__(self, data: Dataset, store: Store):
        self.data, self.store = data, store
        self.sessions: dict[str, CallSession] = {}
        self.realizer = LanguageRealizer()

    def start_call(self, retailer_id: str) -> dict[str, Any]:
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
        self.sessions[call_id] = session
        name = retailer["Retailer_Name"]
        greeting = self._say(session, "hello", name=name)
        self._record(session, "agent", greeting)
        # No purchase data is exposed to the conversation until the answering party is verified.
        safe_retailer = {k: retailer[k] for k in ("Retailer_ID", "Retailer_Name", "City", "State", "Preferred_Language", "Outlet_Type", "Retailer_Segment", "Distributor_ID")}
        return {"eligible": True, "call_id": call_id, "retailer": safe_retailer, "language": lang, "language_code": LANGUAGES.get(lang, "en-IN"), "message": greeting}

    def set_language(self, call_id: str, language: str) -> dict[str, Any]:
        session = self._session(call_id)
        if language not in LANGUAGES:
            raise ValueError("Unsupported language")
        session.language = language
        return {"language": language, "language_code": LANGUAGES[language]}

    def respond(self, call_id: str, message: str, confidence: float = 1.0) -> dict[str, Any]:
        session = self._session(call_id)
        clean = str(message or "").strip()
        if not clean:
            return {"message": self._say(session, "clarify"), "state": self._state(session)}
        self._record(session, "retailer", clean)
        if confidence < 0.62:
            reply = self._say(session, "clarify")
            self._record(session, "agent", reply)
            return {"message": reply, "state": self._state(session), "needs_repetition": True}
        self._detect_language(session, clean)
        low = self._norm(clean)

        if not session.active:
            reply = self._say(session, "finished")
            return {"message": reply, "state": self._state(session)}
        if not session.verified:
            if self._is_wrong_person(low):
                session.active = False
                reply = self._say(session, "wrong")
            elif self._is_yes(low):
                session.verified = True
                context = self.data.context(session.retailer_id)
                rec = next((x for x in context["recommendations"] if int(x.get("Available_Stock_Units", 0)) > 0), None)
                if rec and not session.recommendation_suggested:
                    session.recommendation_suggested = True
                    session.awaiting_recommendation = rec["SKU_ID"]
                    reply = self._say(session, "verified_recommendation", name=self.data.retailer(session.retailer_id)["Retailer_Name"], cycle=int(context["preferences"]["Purchase_Frequency_Days"]), product=f"{rec['Product_Name']} {rec['Pack_Size']}", stock=int(rec["Available_Stock_Units"]), qty=int(rec["Suggested_Units"]))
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

        # Consent and safety controls take precedence over order intent.
        if any(term in low for term in ["do not call", "don't call", "stop calling", "no more calls", "dobara call mat", "phone mat", "call mat"]):
            self.store.set_dnc(session.retailer_id)
            session.active = False
            reply = self._say(session, "dnc")
        elif self._is_human_request(low):
            self.store.add_escalation(self._escalation(session, "human_request", clean))
            reply = self._say(session, "human")
        elif self._is_complaint(low):
            self.store.add_escalation(self._escalation(session, "previous_order_complaint", clean))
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
        elif session.awaiting_recommendation and self._is_yes(low):
            sku = session.awaiting_recommendation
            session.awaiting_recommendation = None
            session.awaiting_quantity_for = sku
            reply = self._say(session, "ask_quantity")
        elif session.awaiting_recommendation and self._is_no(low):
            session.awaiting_recommendation = None
            reply = self._say(session, "recommendation_no")
        elif session.awaiting_quantity_for and session.pending_available_qty and self._is_yes(low):
            sku, qty = session.awaiting_quantity_for, session.pending_available_qty
            session.awaiting_quantity_for, session.pending_available_qty = None, None
            reply = self._add_line(session, self.data.product(sku), qty)
        elif session.awaiting_cross_sell and self._is_yes(low):
            sku = session.awaiting_cross_sell
            session.awaiting_cross_sell = None
            session.awaiting_quantity_for = sku
            reply = self._say(session, "ask_quantity")
        elif session.awaiting_cross_sell and self._is_no(low):
            session.awaiting_cross_sell = None
            reply = "Of course. I will not add that suggestion. Your existing draft remains unchanged."
        elif session.awaiting_quantity_for and self._is_no(low):
            session.awaiting_quantity_for = None
            reply = "No problem. I have not added that product. We can continue with another item or review the current draft."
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
        return re.sub(r"[^\w\s.-]", " ", value, flags=re.UNICODE).strip()

    def _record(self, s: CallSession, role: str, content: str) -> None:
        s.transcript.append({"role": role, "content": content, "at": Store.now()})

    def _detect_language(self, s: CallSession, text: str) -> None:
        # Explicit scripts provide reliable language signals; English code-switching is supported.
        if re.search(r"[\u0B80-\u0BFF]", text): s.language = "Tamil"
        elif re.search(r"[\u0900-\u097F]", text): s.language = "Hindi"
        elif re.search(r"[\u0A80-\u0AFF]", text): s.language = "Gujarati"
        elif re.search(r"[\u0B00-\u0B7F]", text): s.language = "Odia"
        elif re.search(r"[\u0C00-\u0C7F]", text): s.language = "Telugu"
        elif re.search(r"[\u0C80-\u0CFF]", text): s.language = "Kannada"
        elif re.search(r"[\u0D00-\u0D7F]", text): s.language = "Malayalam"
        elif re.search(r"[\u0980-\u09FF]", text): s.language = "Bengali"
        elif re.search(r"[\u0A00-\u0A7F]", text): s.language = "Punjabi"
        elif re.search(r"\b(please|how much|order|pieces|stock|send|available|thank you|confirm)\b", text.casefold()): s.language = "English"

    def _say(self, s: CallSession, key: str, **kwargs) -> str:
        if s.language == "Hindi" and key in HINDI:
            try: return HINDI[key].format(**kwargs)
            except KeyError: pass
        fallback = {
            "hello": "Hello {name}. This is Marico's sales assistant. Am I speaking with {name}?",
            "verified": "Thank you. I can use your purchase history and your distributor's stock snapshot to help. What would you like to replenish?",
            "verified_recommendation": "Thanks {name}. Based on your purchase history and your usual {cycle}-day order cycle, {product} may be due for replenishment. Your mapped distributor snapshot shows {stock} units available. Would you like to consider it? A suggested starting quantity is {qty} units; you choose the final amount.",
            "recommendation_no": "No problem. I will not add that suggestion. Is another product running low?",
            "ask_product": "Which Marico product and pack size would you like?",
            "ask_quantity": "How many sellable units or packs would you like?",
            "ambiguous": "I found more than one matching SKU. Which pack do you mean: {choices}?",
            "quantity_clarify": "Please confirm the quantity as a whole number of sellable pieces or packs.",
            "boxes": "The dataset does not define units per box. I will not guess. Please tell me the number of sellable pieces/packs.",
            "stock": "The mapped distributor has {available} units available; you requested {requested}. Would you like {available}, or a different quantity?",
            "out": "That SKU is currently out of stock at this distributor. {alternative} is an in-stock alternative. Would you like to consider it?",
            "added": "Added {qty} {unit} of {product}. Your draft now has {total} SKU line(s).",
            "summary": "Please review: {summary}. Estimated distributor billing value: ₹{value:,.0f}. Shall I confirm this demo order?",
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
            "cross_sell": "One relevant suggestion: {product} matches your past purchase pattern and is in stock. Would you like to add it?",
            "help": "You can ask about products, pack sizes, quantity, stock, order changes, callbacks, complaints, or a human representative.",
            "finished": "This demo call has ended. Start a new call to continue.",
            "dnc_block": "This outlet is marked Do Not Call. The call was not started.",
        }
        base = fallback.get(key, "How can I help with your Marico order?").format(**kwargs)
        if s.language not in {"Hindi", "English"}:
            return self.realizer.translate(base, s.language)
        return base

    @staticmethod
    def _is_yes(low: str) -> bool:
        return low in YES or any(low.startswith(x + " ") for x in YES)

    @staticmethod
    def _is_no(low: str) -> bool:
        return low in NO or low.startswith("no ") or low.startswith("nahi ")

    @staticmethod
    def _is_wrong_person(low: str) -> bool:
        return any(x in low for x in ["wrong person", "not me", "wrong number", "yeh main nahi", "main nahi hu", "not this person"])

    @staticmethod
    def _is_human_request(low: str) -> bool:
        return any(x in low for x in ["human", "representative", "sales person", "sales rep", "manager", "person se baat", "aadmi se", "insaan se"])

    @staticmethod
    def _is_complaint(low: str) -> bool:
        return any(x in low for x in ["complaint", "wrong order", "incorrect order", "short delivery", "damaged", "galat order", "kam quantity", "quantity galat", "last order"])

    @staticmethod
    def _is_busy(low: str) -> bool:
        return any(x in low for x in ["busy", "call later", "call me after", "baad mein", "baad me", "abhi time nahi", "not now", "after 5", "after five"])

    @staticmethod
    def _is_discount(low: str) -> bool:
        return any(x in low for x in ["discount", "extra off", "kam rate", "rate kam", "chhoot"])

    @staticmethod
    def _is_not_interested(low: str) -> bool:
        return low in {"no", "nahi", "nahin", "not interested", "no order", "nothing today", "abhi nahi"} or "not interested" in low

    @staticmethod
    def _is_competitor_insight(low: str) -> bool:
        return any(x in low for x in ["competitor", "other brand", "promotion", "offer from", "scheme from", "competitor promotion"])

    @staticmethod
    def _extract_callback_window(text: str) -> str:
        match = re.search(r"(?:after|at|around)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)", text, re.I)
        if match: return match.group(1).strip()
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
                return self._say(s, "cross_sell", product=f"{first['Product_Name']} {first['Pack_Size']}")
            return self._say(s, "ask_product")
        if any(x in low for x in ["order", "chahiye", "de do", "bhej do", "bhej dena", "add", "send", "pieces", "piece", "pack", "litre", "ml", "gram", "box", "boxes"]):
            return self._order_intent(s, message)
        # A retailer may accept or ask about a recommended SKU without saying "order".
        if products:
            return self._order_intent(s, message)
        # Quantity-only revision replaces the last SKU quantity; it never increments.
        if s.last_sku and re.search(r"\b(?:make it|change to|change quantity|instead|actually|update to|set to|make that|kar do|kar dijiye)\b", low):
            product = self.data.product(s.last_sku)
            qty, is_box = self._parse_quantity(message, product)
            if is_box: return self._say(s, "boxes")
            if qty is None: return self._say(s, "quantity_clarify")
            s.awaiting_confirmation = False
            return self._add_line(s, product, qty)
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
        if re.search(r"\b(box|boxes|carton|cartons|case|cases)\b", q): return None, True
        if "half dozen" in q or "aadha dozen" in q: return 6, False
        if "dozen" in q or "darjan" in q: return 12, False
        words = {"ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "tin": 3, "three": 3, "char": 4, "four": 4, "paanch": 5, "five": 5, "chhe": 6, "cheh": 6, "six": 6, "saat": 7, "seven": 7, "aath": 8, "eight": 8, "nau": 9, "nine": 9, "das": 10, "ten": 10, "gyarah": 11, "barah": 12, "twelve": 12, "pandrah": 15, "fifteen": 15, "bees": 20, "twenty": 20, "pachees": 25, "tees": 30}
        for word, number in words.items():
            if re.search(rf"\b{word}\b", q): return number, False
        # Remove pack-size numeric tokens so 500 ml is not read as quantity 500.
        cleaned = re.sub(r"\b(?:\d+\s*(?:ml|g|kg|litre|liter|l))\b", " ", q)
        cleaned = re.sub(r"\bP\d{3}\b", " ", cleaned, flags=re.I)
        nums = re.findall(r"\b\d+\b", cleaned)
        if nums:
            value = int(nums[-1])
            return (value, False) if value > 0 else (None, False)
        # Explicit Saffola Gold litres refer to the 1-litre pack under the supplied README rule.
        if product and product["SKU_ID"] == "P006":
            litre = re.search(r"\b(\d+)\s*(?:litre|liter|l)\b", q)
            if litre: return int(litre.group(1)), False
        return None, False

    def _order_intent(self, s: CallSession, message: str) -> str:
        s.awaiting_recommendation = None
        pack_mentions = re.findall(r"\b\d+\s*(?:ml|g|kg|litre|liter|l)\b", self._norm(message))
        sku_mentions = re.findall(r"\bP\d{3}\b", message.upper())
        if len(pack_mentions) > 1 or len(sku_mentions) > 1:
            return self._order_multiple_lines(s, message)
        return self._order_intent_single(s, message)

    def _order_multiple_lines(self, s: CallSession, message: str) -> str:
        """Parse separate SKU/pack clauses; validate every line before mutating the draft."""
        segments = [x.strip() for x in re.split(r"\s+(?:and|aur|plus|along with)\s+|[,;]", message, flags=re.I) if x.strip()]
        parsed: list[tuple[dict[str, Any], int]] = []
        previous: dict[str, Any] | None = None
        retailer = self.data.retailer(s.retailer_id)
        for segment in segments:
            query = segment
            if previous and not re.search(r"\b(?:parachute|saffola|livon|set\s*wet|nihar|P\d{3})\b", query, re.I):
                query = f"{previous['Product_Name']} {query}"
            products = self._match_products(s, query)
            if not products:
                continue
            if len(products) > 1:
                s.awaiting_sku_candidates = [p["SKU_ID"] for p in products]
                choices = ", ".join(f"{p['Product_Name']} {p['Pack_Size']} ({p['SKU_ID']})" for p in products[:5])
                return self._say(s, "ambiguous", choices=choices)
            product = products[0]
            qty, is_box = self._parse_quantity(segment, product)
            if is_box:
                s.awaiting_quantity_for = product["SKU_ID"]
                return self._say(s, "boxes")
            if qty is None:
                s.awaiting_quantity_for = product["SKU_ID"]
                return self._say(s, "ask_quantity")
            stock = self.data.stock(retailer["Distributor_ID"], product["SKU_ID"])
            available = int(stock["Available_Stock_Units"]) if stock else 0
            if available == 0:
                return self._add_line(s, product, qty)
            if qty > available:
                s.awaiting_quantity_for = product["SKU_ID"]
                s.pending_available_qty = available
                return self._say(s, "stock", available=available, requested=qty)
            if qty < int(product["MOQ_Units"]):
                return f"The minimum order quantity for {product['Product_Name']} is {product['MOQ_Units']} {product['Selling_Unit']}. Please confirm a valid quantity."
            parsed.append((product, qty))
            previous = product
        if len(parsed) < 2:
            return self._order_intent_single(s, message)
        # Atomic draft update only after every requested line passes validation.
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
        s.awaiting_quantity_for = None
        return self._add_line(s, product, qty)

    def _add_line(self, s: CallSession, product: dict[str, Any], qty: int) -> str:
        retailer = self.data.retailer(s.retailer_id)
        stock = self.data.stock(retailer["Distributor_ID"], product["SKU_ID"])
        available = int(stock["Available_Stock_Units"]) if stock else 0
        if available == 0:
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
            return f"The minimum order quantity for {product['Product_Name']} is {product['MOQ_Units']} {product['Selling_Unit']}. Please confirm a valid quantity."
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
                return self._say(s, "cross_sell", product=f"{suggestion['Product_Name']} {suggestion['Pack_Size']}")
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
            items.append({"sku_id": sku, "brand": product["Brand"], "product_name": product["Product_Name"], "pack_size": product["Pack_Size"], "quantity": qty, "selling_unit": product["Selling_Unit"], "billing_price_inr": price, "line_value_inr": line_total})
        summary = "; ".join(f"{x['product_name']} {x['pack_size']} x {x['quantity']}" for x in items)
        return {"retailer_id": s.retailer_id, "distributor_id": retailer["Distributor_ID"], "items": items, "order_value_inr": round(total, 2), "summary": summary}

    def _confirm(self, s: CallSession) -> str:
        preview = self._preview(s)
        if not preview["items"]:
            s.awaiting_confirmation = False
            return self._say(s, "ask_product")
        order_id = "DEMO-" + uuid.uuid4().hex[:10].upper()
        order = {"order_id": order_id, "retailer_id": s.retailer_id, "distributor_id": preview["distributor_id"], "items": preview["items"], "order_value_inr": preview["order_value_inr"], "status": "DEMO_CAPTURED", "confirmation_status": "EXPLICIT_RETAILER_CONFIRMATION", "created_at": Store.now()}
        self.store.save_order(order)
        s.order_id, s.awaiting_confirmation, s.active = order_id, False, False
        return self._say(s, "confirmed", order_id=order_id)

    def request_confirmation(self, call_id: str) -> dict[str, Any]:
        s = self._session(call_id)
        if not s.verified: raise PermissionError("Retailer identity must be verified before order review")
        if not s.items: raise ValueError("No valid items in draft order")
        if s.awaiting_quantity_for or s.awaiting_sku_candidates:
            raise ValueError("Resolve the pending SKU or quantity before reviewing the order")
        s.awaiting_cross_sell = None
        s.awaiting_confirmation = True
        preview = self._preview(s)
        reply = self._say(s, "summary", summary=preview["summary"], value=preview["order_value_inr"])
        self._record(s, "agent", reply)
        return {"message": reply, "order_preview": preview, "state": self._state(s)}

    def _state(self, s: CallSession) -> dict[str, Any]:
        return {"call_id": s.call_id, "retailer_id": s.retailer_id, "language": s.language, "language_code": LANGUAGES.get(s.language, "en-IN"), "verified": s.verified, "active": s.active, "items_count": len(s.items), "awaiting_confirmation": s.awaiting_confirmation, "awaiting_quantity_for": s.awaiting_quantity_for, "awaiting_sku_selection": bool(s.awaiting_sku_candidates), "awaiting_cross_sell": bool(s.awaiting_cross_sell), "pending_available_qty": s.pending_available_qty, "awaiting_recommendation": bool(s.awaiting_recommendation), "order_id": s.order_id, "transcript": s.transcript[-80:]}
