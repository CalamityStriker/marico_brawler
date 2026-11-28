# Final validation status — 2026-11-28

## Delivery status

- Second-pass application source and expanded CI workflow are committed to GitHub `main` in `CalamityStriker/marico_brawler`.
- The deliverable contains the application, six supplied synthetic CSV tables, API, deterministic commercial rules, 115-test suite, adversarial/surprise scenarios, benchmark scripts, A100 evaluator, evidence JSON/XML, documentation and five-slide PowerPoint with speaker notes and editable source.
- Local clean-room validation: **115 passed**; Python compilation, browser JavaScript syntax, evaluator CLI and HTTP smoke checks passed.
- The final five-slide widescreen PowerPoint rendered and passed slide overflow validation; all five slides include presenter notes.

## Latest GitHub run

- Run [46166713874](https://github.com/CalamityStriker/marico_brawler/actions/runs/46166713874), commit `a384a6c5fcd2f1312ede5f455e2f2caee5e9d685`.
- Hosted CPU acceptance job: success; **115 tests passed**.
- A100 application/adversarial/stock-matrix job: **115 tests passed**; hardware/CUDA/BF16 validation, occupancy simulation and API benchmark passed.
- The A100 job is marked failed **only because the explicit Qwen translation protected-slot quality gate did not pass**. The full evaluation report and test/benchmark JSON were uploaded.

## A100 model results

- NVIDIA A100-SXM4-40GB, CUDA 12.4, PyTorch 2.6.0+cu124, Transformers 4.51.3; Qwen/Qwen3-8B load 9.38 seconds; peak allocated GPU memory 15.46 GiB.
- On 121 synthetic text utterances across 11 language groups: 90.91% intent accuracy, 90.08% joint intent/slot/language accuracy, 90.91% macro-language intent accuracy, 100% language echo, 100% SKU accuracy on SKU cases, 95.45% quantity accuracy and 100% unit accuracy.
- Parse latency p50 1,951.98 ms and p95 2,474.67 ms; generated throughput 24.36 output tokens/sec.
- Translation protected-slot integrity: **7/9 (77.78%)**, below the 100% gate. Gujarati and Malayalam translations were rejected by the fail-closed validator. The optional model remains disabled by default.

## Performance and scale evidence

- Local single-process loopback: 1,000 reads at 325.35 req/s (p95 213.12 ms); 100 demo orders at 56.64 flows/s (p95 1,038.03 ms), 100/100 persisted, zero errors.
- A100 single-process loopback: 1,000 reads at 164.58 req/s (p95 690.13 ms); 100 demo orders at 25.99 flows/s (p95 1,967.88 ms), 100/100 persisted, zero errors.
- Capacity model: 2,505 simulated peak concurrency; conservative analytical sizing 4,465 channels at 70% utilisation with the stated 12-hour/1.8×/150-second assumptions. This is an occupancy model, not a carrier load test.

## Not production evidence

No real phone calls, carrier CPS/trunks, speech audio/ASR/TTS quality, real inventory reservations, ERP/OMS writes, live human handoff, retailer conversion uplift, sales ROI or production-scale distributed load were tested. Inventory is dated 2026-11-20 (8 days old on validation date) and exceeds the prototype's 3-day freshness SLA. Deterministic business rules remain authoritative; model output cannot set price, stock, quantity, DNC or confirmation state.
