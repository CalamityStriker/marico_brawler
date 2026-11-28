# Scale roadmap: 500,000 outlet call attempts in one day

500,000 outbound **attempts** per day is primarily a carrier, media, regional operations and distributed workflow problem. It is not solved by adding one large GPU. Required capacity depends on attempt duration, successful-answer rate, retry rules, preferred calling windows, carrier calls-per-second limits, concurrency, human transfer volume and market-level policy.

## Capacity assumptions and reproducible occupancy model

The included simulation uses the following explicit assumptions:

| Input | Value | Interpretation |
|---|---:|---|
| Daily unique outlet attempts | 500,000 | Attempts, not successful conversations |
| Calling window | 12 hours | Must be validated against regional calling rules/preferences |
| Peak-to-average arrival factor | 1.8× | Assumed intraday concentration |
| Mean channel occupancy | 150 seconds | Assumption; no real calls were measured |
| Duration distribution | Lognormal, sigma 0.45 | Simulation assumption |
| Target channel utilisation | 70% | Leaves headroom for bursts/retries |
| Seed | 20261128 | Reproducible random stream |

For 12 hours:

- Average arrival rate = 500,000 / 43,200 = **11.574 attempts/sec**.
- Assumed peak arrival rate = 11.574 × 1.8 = **20.833 attempts/sec**.
- Little's Law average concurrency = 11.574 × 150 = **1,736 sessions**.
- Peak concurrency at the assumed peak rate = 20.833 × 150 = **3,125 sessions**.
- At 70% target utilisation, conservative analytical capacity = 3,125 / 0.70 = **4,465 channels**.

The seeded random occupancy simulation observed 2,505 maximum concurrent sessions; at 70% utilisation that is 3,579 channels. Use **4,465** as the more conservative initial planning number until real call-duration and peak-arrival distributions are measured. Machine-readable output is saved in `scale_simulation_500k.json`.

If the target means 500,000 **completed conversations** rather than attempts, attempt volume must be divided by the measured answer rate, with retries and duplicate-contact caps separately modelled. No answer-rate assumption has been inserted here.

## Target production architecture

```mermaid
flowchart TB
  CRM[CRM + retailer master + consent/DNC] --> PLAN[Campaign planner + time-window optimiser]
  PLAN --> QUEUE[Durable regional outbound work queue]
  QUEUE --> ADMIT[Admission control / CPS / trunk limits]
  ADMIT --> CARRIER[Approved dialler / SIP / CPaaS]
  CARRIER --> MEDIA[Regional streaming media gateways]
  MEDIA --> ASR[Streaming multilingual ASR + language ID]
  ASR --> ORCH[Stateless conversation orchestrator]
  ORCH --> POLICY[Deterministic order / consent / stock policy]
  POLICY --> DATA[Retailer + catalogue + price + live ATP APIs]
  ORCH --> MODEL[Batching multilingual model inference pool]
  MODEL --> TTS[Regional streaming TTS]
  TTS --> MEDIA
  POLICY --> OMS[OMS order + transactional inventory reservation]
  ORCH --> HUMAN[Human escalation / callback queue]
  ORCH --> EVENTS[Durable event bus + audit]
  EVENTS --> OBS[Metrics, experiments, alerting and reconciliation]
```

### 1. Campaign and compliance plane

- Eligibility is computed before enqueue: valid consent/lawful basis, DNC, local calling-hour rules, retailer preference, distributor readiness and contact-frequency caps.
- Partition durable queues by region/distributor while preserving retailer-level ordering and deduplication.
- Enforce carrier CPS/trunk caps and global/region kill switches. Retry and backoff must be idempotent and must not bypass opt-out suppression.
- Separate “attempt”, “ring”, “answered”, “verified conversation”, “human transfer” and “accepted OMS order” as distinct events and KPIs.

### 2. Media and AI plane

- Use regional media gateways and streaming ASR/TTS. Evaluate accents, language switching, noise, barge-in, long pauses and product/pack pronunciation.
- Route deterministic common flows to templates; reserve the LLM for constrained intent/slot and language tasks. Avoid a heavyweight model call on every conversational turn.
- Serve the multilingual LLM through a dedicated continuously batched inference pool (for example, vLLM/TGI/SGLang) with per-request deadline, queue depth controls, model version, per-language latency and fallback templates.
- Size model capacity using measured prompt/output tokens per turn, tokens/sec per GPU, peak simultaneous turns and end-to-end latency. The local 121-example evaluation will establish a first baseline; it is not a 500k-call load test.
- Keep ASR, LLM and TTS capacity pools separate so one resource bottleneck does not starve the others. A100 class GPUs can support model inference workloads, but carrier channels and audio processing require their own capacity plan.

### 3. Transaction plane

- Use versioned catalogue, billing-price, promotion, retailer mapping and available-to-promise APIs.
- At order submission, revalidate stock/price, reserve inventory transactionally and create the OMS order with an idempotency key.
- Do not tell a retailer an order is placed until the OMS acknowledges it. Handle partial fulfilment, reservation expiry, price changes and retries explicitly.
- Keep an immutable audit trail of identity/consent, transcript policy, SKU/pack/qty, price version, stock version, confirmation and human handoff.

### 4. Data, observability and resilience

- Cache catalogue and retailer context with version metadata; use a short TTL for stock/price. Never use a stale cache as the source of truth at commit.
- Use stateless orchestrators, durable conversation event state, shared session state, multi-zone queues and regional failover. Provide human callback fallback when carrier/model/OMS dependencies fail.
- Monitor attempts/sec, answer rate, concurrency, ASR first partial/final latency, LLM TTFT and turn latency, TTS first audio, abandonment, drop rate, escalation success, queue lag, stock mismatch, order reconciliation and cost per accepted order.
- Apply least-privilege access, encryption, PII redaction, retention limits, audit logging and market-specific data residency.

## Phased rollout

1. **Prototype:** synthetic data, browser role-play, deterministic sales logic and reproducible tests (this repository).
2. **Integration pilot:** approved CPaaS, real consent/DNC source, live stock/price and OMS sandbox, human handoff, small consenting outlet cohort.
3. **Regional scale:** one or two languages/markets, 5k–20k daily attempts, staged concurrency ramp, carrier CPS and inference cost baselines.
4. **Multi-region:** 50k–100k/day, durable distributed sessions, language-specific quality gates, live inventory/OMS reconciliation and 24×7 operations.
5. **500k/day:** expand carrier trunks, regional media gateways, ASR/TTS/model pools and OMS capacity from measured peak demand; run surge, soak, retry-storm and dependency-failure tests before expansion.

## Non-negotiable scale gates

Consent/DNC and calling-time approval; language/accent quality per market; live stock reservation and idempotent OMS commit; zero unconfirmed orders; human fallback; carrier CPS approval; per-market unit economics; load/soak/chaos tests; security/privacy approval; retailer complaint handling; reconciled outcomes. A successful A100 run or a local HTTP benchmark is not evidence of these production capacities.
