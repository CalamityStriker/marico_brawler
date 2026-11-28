# Roadmap from prototype to production

## Phase 0 — complete prototype evidence

- Preserve the supplied synthetic tables and report the 19-scenario / 20-described and 200-inventory / 100-described discrepancies.
- Keep deterministic commercial controls and adversarial regression tests; measure latency, model quality and 500k/day channel occupancy separately.
- Run browser/device checks for speech recognition/playback, fallback and accessibility. Browser voice is not a carrier call.
- Validate model selection and GPU inference before considering any fine-tuning. The current sample does not justify training new weights.

## Phase 1 — integration pilot

- **Telephony:** approved CPaaS/SIP with consented or synthetic test contacts, answer-machine detection, call recording notice, barge-in, DTMF and kill switch.
- **Identity and consent:** governed retailer master, consent/lawful basis, DND scrubbing, number ownership and calling-window enforcement before campaign enqueue.
- **Commercial data:** versioned catalogue, distributor mapping, price, approved scheme/promotion, live available-to-promise and credit APIs.
- **Orders:** OMS sandbox with idempotency, stock reservation, acknowledgement, cancellation and reconciliation events. Do not mark an order placed until OMS acknowledgement.
- **Human operations:** CRM queue for complaint, callback, unusual price/credit, repeated ambiguity and explicit transfer, with SLA and summary.
- **Governance:** privacy notice, DPIA/legal review, data-retention schedule, PII redaction, role access, encryption, audit, vendor/model terms and regional residency.

## Phase 2 — language and market quality

- Build consented and independently annotated audio/transcript sets by language, accent, noise, code-switching, product/pack and intent.
- Compare browser/vendor/hosted ASR and TTS; measure word/slot error, latency, interruptions and native-speaker preference.
- Run the Qwen3 pretrained baseline on a frozen text holdout. Consider fine-tuning only when sufficient reviewed data exists and held-out gains justify operational complexity.
- Put uncertain/high-value orders in human-in-the-loop review and run shadow mode before enabling any OMS submission.

## Phase 3 — scale and unit economics

- Deploy durable regional queues, stateless orchestrators, shared session state, media gateways, independently scaled ASR/LLM/TTS and multi-zone failover.
- Load/soak/chaos-test by regional calling windows, carrier CPS, p50/p95 call duration, peak concurrency, inference turn load, retry storms and OMS rate limits.
- Experiment at retailer level against human calling; measure accepted and fulfilled conversion, contribution, AOV, assortment, complaints, opt-outs and cost per order.
- Expand 5k–20k, 50k–100k and then 500k/day only after safety, reliability, language and cost gates pass.

## Production acceptance criteria

Agree numerical thresholds with Marico before launch: zero DNC violations, zero unconfirmed orders, zero known stock oversells at commit, price correctness, per-language slot accuracy and native-speaker quality, low complaint/opt-out rates, complete OMS reconciliation, human handoff coverage, privacy/security approval, failover tests and positive incremental contribution after all costs.
