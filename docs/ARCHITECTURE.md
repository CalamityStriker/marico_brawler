# Product and technology architecture

## Prototype architecture

```mermaid
flowchart LR
  R[Retailer / call role-play] --> UI[Call Studio web app]
  UI --> STT[Browser speech recognition\nwhen supported]
  STT --> API[FastAPI conversation API]
  UI -->|typed transcript / TTS| API
  API --> POL[Deterministic policy + dialogue state]
  POL --> DATA[Validated CSV data layer]
  DATA --> RM[Retailer + preferences]
  DATA --> PH[Purchase history]
  DATA --> PM[Product catalogue]
  DATA --> DI[Mapped distributor inventory]
  POL --> DB[(SQLite demo records)]
  POL -->|optional wording only| LLM[OpenAI-compatible\nLLM endpoint / A100]
  API --> UI
  UI --> TTS[Browser speech synthesis\nwhen supported]
  DB --> OPS[Orders / callbacks / escalations / insights]
```

## Components

| Layer | Prototype implementation | Production direction |
|---|---|---|
| Voice interface | Responsive browser Call Studio; microphone and speaker via browser Web Speech APIs; typed fallback | Approved outbound dialler/SIP or CPaaS, call recording notice, interruption/barge-in and DTMF fallback |
| Speech-to-text | Browser `SpeechRecognition` when available | Streaming multilingual ASR with confidence, diarisation and noisy-line adaptation |
| Text-to-speech | Browser `speechSynthesis` | Low-latency natural Indian-language TTS, voice consistency and pronunciation lexicon |
| Language adaptation | Explicit language selection, script detection, Hindi/English phrasebook | Language ID + code-switch-aware ASR/LLM/TTS, evaluated per regional accent |
| Conversation logic | FastAPI + explicit session state machine | Versioned workflow engine, policy service, idempotent event stream and human handoff |
| Business decisions | Deterministic Python policy: SKU, quantity, billing price, stock, confirmation | Same policy boundary with tested rule service; LLM cannot override commercial controls |
| Recommendation | Purchase cycle, history and preference mapping | Calibrated next-best-action ranking with experimentation and causal uplift evaluation |
| Data | Six validated synthetic CSVs | Governed retailer/product/distributor/price/stock APIs and data contracts |
| Order persistence | SQLite demo store | Distributor OMS adapter, transactional stock reservation, idempotency key and order status callback |
| AI wording | Optional OpenAI-compatible endpoint; translation only | Hosted model endpoint with A100/GPU autoscaling, guardrails, tracing and fallback templates |

## Conversation request sequence

```mermaid
sequenceDiagram
  participant Retailer
  participant UI as Call Studio
  participant API as FastAPI
  participant Policy as Sales Policy
  participant Data as Dataset / Inventory
  participant Store as Demo Store
  Retailer->>UI: Answer simulated outbound call
  UI->>API: Start session for retailer ID
  API->>Policy: Apply DNC + preferred language
  Policy-->>UI: Identity-verification greeting
  Retailer->>UI: Confirm identity
  UI->>API: Transcript + ASR confidence
  API->>Policy: Verify, then load retailer context
  Policy->>Data: History + preferences + mapped distributor stock
  Data-->>Policy: Ranked in-stock suggestions
  Policy-->>UI: Personalised suggestion / question
  Retailer->>UI: SKU, pack, quantity or query
  UI->>API: Message
  API->>Policy: Parse and validate intent
  Policy->>Data: Resolve SKU, price and distributor stock
  Data-->>Policy: Validated commercial facts
  Policy-->>UI: Draft line / clarification / exception
  Retailer->>UI: Request review
  UI->>API: Explicit review action
  API->>Policy: Build read-back summary
  Policy-->>UI: SKU, pack, quantity, billing total
  Retailer->>UI: Explicit confirmation
  UI->>API: Confirm reviewed draft
  API->>Store: Persist structured DEMO_CAPTURED order
  Store-->>UI: Demo order ID + status
```

## API and event model

The public prototype routes are listed in [API_REFERENCE.md](API_REFERENCE.md). Sessions are held in process memory, while confirmed orders, callbacks, escalations, insights and DNC overrides use SQLite. Production should externalise session/event state (for example, Redis + a durable message bus) so a call can survive worker replacement and transfer between AI and human agent.

The order record includes a generated order ID, retailer/distributor IDs, SKU, sellable quantity, billing price and line total, estimated order total, timestamp, `DEMO_CAPTURED` status and explicit-confirmation marker. It is not sent to a distributor.

## Model boundary

The LLM is optional and may only translate/realise policy-approved wording. It does not select the SKU, compute quantities, quote pricing, check stock, authorise discounts, decide whether an order is confirmed or suppress an escalation. These decisions stay in deterministic code, are covered by tests, and can fall back to fixed templates when the model is unavailable. This is important for both latency and commercial correctness.

## Security and reliability controls

The demo checks identity before personal purchase context is included in the call response, respects DNC, logs structured exceptions, and does not expose live credentials. The prototype is not yet a production security boundary: it has no user authentication, RBAC, PII encryption/key management, telephony consent service, secrets vault, distributed rate limit, or audit retention controls. Those are mandatory production work, not implied by this architecture.
