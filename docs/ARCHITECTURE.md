# Product and technology architecture

## Prototype architecture

```mermaid
flowchart LR
  R[Retailer / call role-play] --> UI[Call Studio web app]
  UI --> STT[Browser speech recognition when supported]
  UI -->|typed transcript| API[FastAPI conversation API]
  STT --> API
  API --> STATE[Bounded dialogue state + per-call lock]
  STATE --> RULES[Deterministic sales policy]
  RULES --> DATA[Validated CSV data + stock index]
  DATA --> RM[Retailer + preferences]
  DATA --> PH[Purchase history]
  DATA --> PM[SKU catalogue + MOQ + billing price]
  DATA --> DI[Mapped distributor snapshot]
  RULES --> STORE[(SQLite demo records)]
  RULES --> NLU[Optional Qwen3-8B NLU/translation]
  NLU -->|typed candidates / translated policy text only| RULES
  API --> UI
  UI --> TTS[Browser speech synthesis when supported]
  STORE --> OPS[Demo orders / callbacks / escalations / insights]
```

## Components and honest prototype boundaries

| Layer | Implemented now | Production direction |
|---|---|---|
| Voice interface | Browser microphone/speaker via Web Speech APIs where supported; typed text fallback | Approved outbound telephony/SIP/CPaaS, recording disclosure, barge-in and DTMF fallback |
| ASR | Browser `SpeechRecognition`; confidence is passed to policy, missing confidence defaults conservatively | Streaming regional ASR with Indian accents, code-switching, noise and interruption evaluation |
| TTS | Browser `speechSynthesis` | Neural Indian-language TTS with pronunciation lexicon, latency and voice QA |
| Language selection | Explicit language picker + Indic-script/code-switch detection; local Hindi/English phrasebook | Language ID integrated with ASR/TTS, human-reviewed translations by region |
| Dialogue orchestration | FastAPI state machine, per-call locks, 80-message transcript cap, 30-minute active idle expiry and 5-minute closed-session retention | Durable event-driven workflow, shared session store, replay/idempotency and transfer to human CRM |
| Commercial policy | Deterministic Python code for identity, DNC, SKU, MOQ, quantity, price, stock, review and confirmation | Same versioned policy boundary with live data APIs, audited overrides and transactional safeguards |
| NLU | Optional pretrained Qwen3-8B intent/slot candidate parsing for otherwise unclassified text; strict catalogue tuple validation | Separately batched inference service with deadlines, model routing and per-market quality gates |
| Recommendation | Explainable cadence/brand/history/stock score and one contextual cross-sell | Calibrated recommender validated by retailer-level controlled experiments and incremental contribution |
| Data | Six validated synthetic CSV tables and indexed distributor/SKU lookup | Governed retailer, catalogue, price, inventory, promotion and consent APIs |
| Order persistence | SQLite `DEMO_CAPTURED` records; no external submission | OMS API with idempotency key, live ATP recheck, inventory reservation, acknowledgement and reconciliation |

## Conversation request sequence

```mermaid
sequenceDiagram
  participant Retailer
  participant UI as Call Studio
  participant API as FastAPI
  participant Policy as Deterministic Policy
  participant NLU as Optional Qwen3
  participant Data as Data + Inventory
  participant Store as Demo Store
  Retailer->>UI: Answer simulated call
  UI->>API: Start retailer session
  API->>Policy: DNC + identity greeting
  Retailer->>UI: Verify identity
  UI->>API: Transcript + ASR confidence
  API->>Policy: Identity gate
  Policy->>Data: Purchase context + mapped distributor stock
  Data-->>Policy: Due/orderable recommendations
  Retailer->>UI: SKU / pack / quantity / query
  Policy->>NLU: Only if no deterministic rule matched
  NLU-->>Policy: Typed intent/slot candidates (not commercial truth)
  Policy->>Data: Exact SKU, MOQ, stock and billing price validation
  Data-->>Policy: Validated synthetic commercial facts
  Policy-->>UI: Draft / clarification / exception
  Retailer->>UI: Request review
  UI->>API: Explicit review
  API->>Policy: Read-back SKU, pack, quantity, price and stock provenance
  Policy-->>UI: Demo order confirmation question
  Retailer->>UI: Explicit yes after review
  UI->>API: Confirm
  API->>Store: Persist one DEMO_CAPTURED order
  Store-->>UI: Demo order ID
```

## Model and data boundary

Qwen3-8B is optional and disabled unless configured. The evaluator uses a fixed 121-example synthetic multilingual text holdout; a separate translation check tests preservation of locked SKU/pack/quantity/currency tokens. The model is not fine-tuned because the challenge provides no representative audio, human transcripts or sufficiently large independent utterance labels. The deterministic engine remains authoritative even when the model is enabled. A separate model selection/training decision and A100 test design is documented in [MODEL_SELECTION_AND_TRAINING.md](MODEL_SELECTION_AND_TRAINING.md).

## API, state and reliability

Routes are listed in [API_REFERENCE.md](API_REFERENCE.md). Session state remains in process memory, bounded by TTL and transcript retention. SQLite stores confirmed demo orders, callbacks, escalations, insights and DNC overrides. A single-process per-call lock prevents concurrent state mutation and duplicate demo confirmation; production needs shared state, durable events, multi-worker idempotency and transactional persistence.

## Security and limitations

The demo checks identity before exposing personal purchase context, blocks DNC, logs structured exceptions and never places calls. It is not a production security boundary: authentication/RBAC, encryption/key management, secrets vault, consent service, rate limits, privacy/legal approval, recording policy, regional data residency and audited retention are not yet implemented. Do not expose it to real retailer PII or real contact identifiers.
