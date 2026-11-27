# Scale roadmap: 500,000 outlets called in one day

500,000 outbound call attempts/day is a contact-centre and carrier-capacity problem as much as an AI problem. Capacity depends on attempt duration, answer rate, retry policy, local time windows, carrier connect limits, conversation occupancy and human escalation rate. The values below are planning arithmetic, not a vendor quote or benchmark.

## First-pass capacity arithmetic

Assume the target is 500,000 **attempts** across a 12-hour operating day. If the target instead means 500,000 successful conversations, required attempts are higher by the inverse of the answer rate.

| Operating window | Average dial attempts/second |
|---|---:|
| 8 hours | 17.36 |
| 10 hours | 13.89 |
| 12 hours | 11.57 |

For a 12-hour day, assume 150 seconds of average call occupancy per attempt and 70% planned utilisation:

- Average concurrent sessions = 11.57 attempts/s × 150 s ≈ **1,736**.
- Concurrency with 30% headroom (70% utilisation) ≈ **2,480**.
- A 1.8× peak-hour multiplier implies roughly **4,460** concurrent sessions at that planning utilisation.

If the same 500,000 attempts were compressed into 8 hours, concurrency at 150-second occupancy would be ≈2,604 at 100% occupancy; with 70% utilisation and a 1.8× peak factor, plan near **6,700**. Capacity must be recalculated using measured mean and p95 occupancy, answer rates and market calling windows. If 500,000 means completed retailer conversations, multiply the attempt budget by `1 / answer_rate` and model retries separately.

## Target production architecture

```mermaid
flowchart TB
  S[CRM + distributor data + consent/DND] --> Q[Campaign planner + time-window optimiser]
  Q --> K[Durable outbound work queue]
  K --> D[Dialler / SIP / CPaaS capacity pool]
  D --> V[Streaming media gateway]
  V --> A[ASR + language ID]
  A --> O[Conversation orchestrator]
  O --> P[Deterministic sales policy]
  P --> C[Cache + live catalogue/price/ATP APIs]
  O --> M[LLM inference pool]
  M --> T[TTS / audio stream]
  T --> V
  O --> H[Human agent transfer queue]
  P --> OMS[OMS order API + inventory reservation]
  O --> E[Event bus / analytics / audit]
  E --> W[Monitoring + experimentation]
```

### 1. Campaign and compliance plane

- Build daily eligible lists using consent, DND, preference, territory and distributor data. Apply local calling-time rules and contact-frequency caps before scheduling.
- Use a durable queue (Kafka/Pulsar/SQS-equivalent) partitioned by region/distributor and retailer key. Persist attempts and outcomes before advancing a retailer to the next retry.
- Use deterministic retry/backoff, idempotency, suppression after opt-out, number reputation controls and a global kill switch.
- Protect carrier capacity with admission control, CPS limits, trunk reservation and circuit breakers. Agree throughput and number provisioning with the telephony provider before rollout.

### 2. Real-time media and AI plane

- Stream audio through a regional media gateway; detect answer machine, silence, interruptions and barge-in.
- Run streaming ASR with language identification and confidence. Use regional vocabulary, product names, pack sizes and code-switch evaluation sets.
- Route simple intents to deterministic dialogue templates; use LLM reasoning only inside narrowly scoped, validated tasks. Avoid a large model call for every turn.
- Batch or stream TTS by language/voice. Cache static phrases and product pronunciations. Use low-latency regional inference pools.
- A100-class GPUs can serve a quantised/optimised conversational model or multilingual speech model, depending on the selected stack. Separate ASR, LLM and TTS capacity pools so one bottleneck does not consume all GPU memory. Autoscale on queue depth, time-to-first-token/audio and p95 latency—not GPU utilisation alone.

### 3. Transaction plane

- Read catalogue, price, promotions, retailer mapping and available-to-promise inventory through versioned APIs.
- Before order submission, revalidate stock and price, reserve inventory and create an OMS order with an idempotency key. Handle partial fulfilment and reservation expiry explicitly.
- Publish order status events back to the orchestrator. Never tell a retailer an order is placed until the OMS confirms acceptance.
- Keep a transactional audit of identity verification, consent, transcript/recording policy, SKU, quantities, price version, stock version, confirmation and human intervention.

### 4. Data, observability and resilience

- Cache relatively static catalogue and retailer context, but use short TTLs and version/freshness metadata for price and inventory. Do not treat stale cache as authoritative for order commit.
- Use regional service deployment, multi-zone queues, stateless orchestrators and durable conversation event state. Provide failover to a human callback queue when model or carrier services fail.
- Monitor attempts/s, answer rate, concurrent sessions, ASR/TTS latency, model TTFT/turn latency, abandonment, call drops, transfer success, queue lag, cost per completed order, stock mismatch and OMS reconciliation.
- Redact or tokenise personal data in logs. Apply role-based access, encryption, secrets management, retention limits and audited access to transcripts/recordings.

## Phased rollout

1. **Prototype:** synthetic dataset, browser role-play, deterministic order logic and unit tests (this repository).
2. **Integration pilot:** approved CPaaS, real identity/consent source, live catalogue/stock/OMS sandbox, human transfer, small outlet cohort.
3. **Regional scale:** one or two languages/regions, 5k–20k daily attempts, controlled concurrency ramps, carrier and model cost baseline.
4. **Multi-region:** 50k–100k/day, active-active queue processing, language-specific quality gates, distributor reconciliation and 24×7 operations.
5. **500k/day:** expand carrier trunks, media gateways, ASR/TTS/LLM pools and regional orchestration based on measured peak capacity; test traffic surges, partial outages and emergency stop.

## Non-negotiable gates before 500k/day

Legal/consent and DND clearance; verified contact-time policy; live price and inventory APIs; OMS idempotency and reconciliation; language/accent quality thresholds; human escalation coverage; load and chaos tests; security/privacy approval; retailer complaint handling; per-market unit economics. A working demo or an A100 runner alone does not establish these capacities.
