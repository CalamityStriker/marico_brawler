# Prototype results and validation

**Analysis date:** 2026-11-28. **Dataset:** supplied Marico synthetic CSV pack. **Scope:** functional simulation prototype, adversarial tests, single-process API benchmarks and pretrained A100 inference evaluation. No live retailer call or OMS transaction was performed.

## Dataset findings

- 100 retailers, 20 SKUs, 1,000 purchase-history lines, 10 distributors, 200 distributor–SKU inventory snapshots, 100 preferences and 19 supplied scenarios.
- 97 source-eligible outlets after excluding 3 source DNC records.
- 806/1,000 purchase lines (80.6%) are due under the explicit 80%-of-purchase-cycle assumption. This is a cadence signal, not retailer on-hand stock.
- **740 of 806 due lines (91.8%)** meet the mapped distributor stock/MOQ test; 66 due lines do not.
- ₹1,918,060 indicative monthly distributor-billing proxy from average monthly quantity × distributor billing price. It is not revenue, order book or incremental uplift.
- Inventory: 141 Available, 43 Low stock and 16 Out of stock. All supplied rows were last updated 2026-11-20; the snapshot was 8 days old on 2026-11-28 and outside the prototype's 3-day freshness SLA.
- The brief describes 20 scenarios and 100 inventory rows; delivered files contain 19 scenario rows and 200 inventory rows (the complete 10 × 20 matrix). No missing source row was fabricated.

## Deterministic application validation

- Latest local suite: **115 passed**; hosted CPU suite and A100-hosted application suite also passed 115 tests each.
- Six dedicated surprise-theme tests cover Hindi-to-English switching, mapped distributor out-of-stock, incorrect previous-order complaint/handoff, mid-order quantity change, ten-box ambiguity, and refusal with callback.
- The API boundary asserts simulation-only calls, `live_dialing_enabled: false`, and absence of dial/dispatch/OMS-write routes.
- Adversarial order-state checks cover false confirmation, quantity changes, exact SKU/pack, atomic multi-SKU handling, MOQ, stock changes before read-back, callbacks, complaints, DNC and human handoff.
- 24 parallel confirms for one session must persist exactly one order; 64 concurrent turns and session lifecycle/pruning are also tested.
- Python compilation, browser JavaScript syntax, evaluator CLI and local HTTP smoke checks passed.

## Local performance evidence

One Uvicorn worker, loopback HTTP, 48 client workers:
- 1,000 mixed reads: **325.35 req/s**, p50 127.30 ms, p95 213.12 ms, p99 319.83 ms, zero errors.
- 100 demo order flows: **56.64 flows/s**, p50 714.86 ms, p95 1,038.03 ms, p99 1,516.49 ms, 100/100 persisted, zero errors.

## A100 application and API evidence

Run [46166713874](https://github.com/CalamityStriker/marico_brawler/actions/runs/46166713874) verified A100-SXM4-40GB, CUDA 12.4, PyTorch 2.6.0+cu124, Transformers 4.51.3 and BF16. All 115 A100-hosted app/adversarial/stock-matrix tests, the 500k occupancy simulation and the loopback API benchmark passed.
- A100 loopback: 1,000 reads at **164.58 req/s** (p50 182.91 ms, p95 690.13 ms, p99 1,391.71 ms), zero errors.
- 100 demo orders: **25.99 flows/s** (p50 1,280.82 ms, p95 1,967.88 ms, p99 2,025.04 ms), zero errors and 100/100 persisted.

These are single-process prototype measurements, not carrier, distributed or production capacity results.

## Qwen3-8B pretrained text-NLU evaluation

The model loaded in 9.38 seconds and used 15.46 GiB peak allocated GPU memory. On 121 synthetic utterances across 11 language groups it achieved **90.91% intent accuracy**, **90.08% joint intent/slot/language accuracy**, **90.91% macro-language intent accuracy**, **100% SKU accuracy on SKU cases**, **95.45% quantity accuracy**, **100% quantity-unit accuracy** and **100% preferred-language echo accuracy**. Parse p95 latency was 2,474.67 ms and generated throughput was 24.36 output tokens/sec. Per-language intent ranged from 72.73% (Assamese) to 100%.

The model did **not** clear its combined admission gate: protected product/pack/quantity/price integrity was **7/9 (77.78%)** on regional translation cases. Gujarati and Malayalam translations failed closed, below the required 100%. The GitHub A100 job correctly ended non-zero for this quality gate even though GPU setup, app suite, scale simulation, API benchmark and NLU extraction thresholds passed. Keep the model disabled by default. It fails closed and falls back to a configured language-realisation endpoint or English policy-authored text. Native-speaker fluency review is still required; this is a synthetic text fixture, not speech evidence. Full report and per-language cases: `docs/evidence/a100-run-461667/nlu_gpu_evaluation.json`.

## Capacity model and boundaries

A 500k-attempt/12-hour occupancy simulation with 1.8× peak factor, assumed 150-second mean duration and 70% utilisation observed 2,505 peak concurrency; conservative analytical sizing is 4,465 channels. This is a model, not a telephony or carrier load test.

No real phone call, retailer consent, distributor stock reservation/dispatch, OMS write, payment, human-agent transfer, conversion uplift or sales ROI was measured. Browser speech is not carrier-integrated ASR/TTS. The dataset is synthetic and too small to justify supervised sales-dialogue fine-tuning.
