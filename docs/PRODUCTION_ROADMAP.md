# Roadmap from prototype to production

## Phase 0 — close prototype gaps

- Keep the supplied synthetic pack immutable and versioned; reconcile the 19-scenario / 20-described and 200-inventory / 100-described discrepancies with the challenge owner.
- Expand deterministic tests with fuzzed quantities, code-switching, duplicate/replayed messages, stock changes between draft and submission, and failure recovery.
- Run browser/device tests for microphone, playback, interruption and accessibility.

## Phase 1 — controlled integration pilot

- **Telephony:** connect an approved consent-based CPaaS/SIP provider using synthetic or lawfully approved test numbers. Add answer-machine detection, barge-in, recording notice and secure handoff.
- **Identity/consent:** integrate retailer master and consent/DND suppression, number ownership and time-window policy; identity verification must precede personalised data disclosure.
- **Commercial data:** connect versioned catalogue, price, approved promotion, distributor mapping, live available-to-promise and credit/limit APIs.
- **Orders:** submit through an OMS sandbox with stock reservation, idempotency key, acknowledgement and cancellation status. Reconcile every created order.
- **Human operations:** queue callback and escalation tasks into CRM/contact-centre tooling with SLA, reason code and transcript summary.
- **Governance:** approve privacy notices, retention, redaction, access controls, encryption, vendor DPAs and model/data usage boundaries.

## Phase 2 — regional production

- Evaluate ASR and TTS by language, accent, background noise, gender/voice preference, interruption and product/pack pronunciation. Set per-language acceptance thresholds.
- Run a controlled retailer-level experiment against human calling. Measure order conversion, AOV, assortment, repeat purchase, complaints, opt-outs and cost/order.
- Introduce human-in-the-loop review for low-confidence or high-value orders and exceptions.
- Use shadow mode for recommendations and order previews before allowing any automated OMS submission.

## Phase 3 — national scale

- Deploy durable queues, stateless conversation workers, distributed session state, regional inference/media pools, autoscaling and observability.
- Load test by market-specific calling windows, carrier CPS, concurrency, average/p95 call duration, model tokens/audio seconds and human handoff load.
- Add model routing, template fallback, safety classifiers, prompt/version management, audit sampling and continuous regression suites.
- Launch progressively by distributor and language; maintain kill switches and a human fallback during each expansion.

## Production acceptance criteria

Define numerical thresholds with Marico before launch. At minimum: zero DNC violations; zero orders without explicit confirmation; zero known stock oversells at commit; audited price correctness; high SKU/pack/quantity accuracy by language; low complaint and opt-out rates; reliable OMS reconciliation; approved privacy/security controls; tested failover; and positive incremental contribution after telephony, AI and human exception costs.
