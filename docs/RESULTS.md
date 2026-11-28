# Prototype results and validation

**Analysis date:** 2026-11-28. **Dataset:** supplied Marico synthetic CSV pack. **Scope:** local functional prototype, adversarial acceptance tests, local single-process performance benchmark and A100 evaluation workflow. No live retailer call or OMS transaction was performed.

## Dataset findings

- 100 retailers, 20 SKUs, 1,000 purchase-history lines, 10 distributors, 200 distributor–SKU inventory snapshots, 100 preferences and 19 scenarios.
- 97 source-eligible outlets after excluding 3 source DNC records.
- 806/1,000 purchase lines (80.6%) are due under the explicit 80%-of-purchase-cycle assumption. This is a cadence signal, not retailer on-hand stock or proof of an empty shelf.
- **740 of 806 due lines (91.8%)** meet the mapped distributor stock/MOQ test; **66 due lines** do not. The prototype therefore separates “due” from “orderable from the distributor snapshot”.
- ₹1,918,060 indicative monthly distributor-billing value from average monthly quantity × distributor billing price. This is a descriptive synthetic run-rate proxy, not revenue, order book or incremental uplift.
- Inventory: 141 Available, 43 Low stock and 16 Out of stock. All rows were last updated **2026-11-20**; as of 2026-11-28 the snapshot is **8 days old** and outside the prototype's 3-day freshness SLA.
- The brief describes 20 scenarios and 100 inventory rows; the delivered files contain 19 scenario rows and 200 inventory rows (the full 10 distributors × 20 SKUs matrix). No missing source record was fabricated.

## Deterministic application validation

- Latest local suite: **114 passed**.
- Full mapped distributor/SKU matrix checked, not a random subset.
- All six live-evaluation surprise themes have dedicated tests: Hindi-to-English switching, mapped out-of-stock request, incorrect previous-order complaint/handoff, mid-order quantity change, ten-box ambiguity, and refusal with callback.
- Simulation-only contract is tested at the API boundary: call start declares `simulation_only`, call-plan returns `live_dialing_enabled: false`, and no dial/dispatch/OMS-write route is exposed.
- Adversarial order-state checks include false-confirmation phrases, quantity changes, exact SKU/pack resolution, multi-SKU atomicity, MOQ, stock changes before final read-back, callbacks, complaints, DNC and human handoff.
- 24 parallel confirm requests for the same session are required to persist exactly one order; 64 concurrent turns are checked for state/lock safety.
- Session lifecycle tests exercise 5,000 session heap/prune behaviour, 80-message transcript cap, 30-minute active idle expiry and 5-minute closed-session retention.
- `python -m compileall -q app tests scripts` and `node --check app/static/app.js` pass.

## Local performance evidence

Latest reproducible local benchmark (one Uvicorn worker, loopback HTTP, 48 client workers):

- 1,000 mixed read requests: **343.87 requests/sec**, p50 119 ms, p95 221 ms, p99 344 ms, zero errors.
- 100 end-to-end demo order flows: **61.99 flows/sec**, p50 663 ms, p95 960 ms, p99 1,064 ms, zero errors; 100/100 orders persisted.
- 500k/day occupancy model: **4,465 analytic channels** at 70% target utilisation under stated assumptions; random occupancy simulation observed 2,505 max simultaneous calls. See `VALIDATION_AND_TESTING.md` and the machine-readable JSON files for assumptions and complete output.

These are local prototype measurements, not a carrier, multi-node, GPU inference throughput or production capacity test.

## A100 model evaluation

The A100 workflow is configured to install CUDA 12.4 + Transformers 4.51.3 and evaluate pretrained `Qwen/Qwen3-8B` in BF16 where supported. The fixed synthetic holdout contains 121 examples (11 languages × 11 classes). The actual A100 model report has **not yet been produced for the 114-test revision**; therefore no model accuracy, native-language fluency or GPU token-throughput claim is made here until the workflow artifact is inspected.

## Boundaries

No real phone call, retailer consent, distributor stock reservation, distributor dispatch, OMS delivery, payment, human-agent transfer, conversion uplift or sales ROI was measured. Call sessions are process-local and orders are clearly marked demo-only. The browser microphone and speaker use browser Web Speech APIs where available; this is not a carrier-integrated ASR/TTS system. The optional A100 model is a bounded NLU/translation layer, not a learned sales policy. The dataset is too small and lacks real annotated audio/transcripts to justify custom fine-tuning.
