# Validation, test strategy and reproducible evidence

## Automated acceptance

Latest clean-room local run: **115 passed**. Hosted CPU and A100-hosted application suites each also passed **115 tests**. The suite checks:

- Every supplied `CS01`–`CS19` scenario and six dedicated surprise cases.
- Full 10 × 20 distributor/SKU stock matrix, catalogue/pack tuple, price, MOQ and stock freshness.
- Identity and DNC gates, complaint/human handoff, callbacks, refusals, explicit affirmative confirmation, stale read-back invalidation on quantity changes, no inferred box conversion and atomic multi-SKU requests.
- Concurrent confirms (24 requests for one session → exactly one persisted order), 64 concurrent turns, bounded transcript, 5,000-session pruning and TTL behaviour.
- NLU schema/extraction validation, exact catalogue matching, and translation protected-token preservation/fail-closed behavior.
- API simulation boundary, no live-dial or OMS-write capability, safe model-status surface and no secret disclosure.

Commands:

```bash
python -m compileall -q app tests scripts
node --check app/static/app.js
pytest -q
python scripts/evaluate_nlu.py --help
```

## Local single-process loopback benchmark

One Uvicorn worker, 48 client workers:
- 1,000 mixed read requests: 325.35 req/s; p50 127.30 ms; p95 213.12 ms; p99 319.83 ms; zero errors.
- 100 end-to-end demo orders: 56.64 flows/s; p50 714.86 ms; p95 1,038.03 ms; p99 1,516.49 ms; 100/100 persisted; zero errors.

## Occupancy model

The seeded simulation uses 500,000 attempts over 12 hours, a 1.8× peak-to-average factor, assumed 150-second mean occupancy and 70% target utilisation. It observed 2,505 peak concurrent sessions; analytic sizing is 4,465 channels. This excludes carrier CPS/trunks, retries, ASR/TTS/model concurrency and OMS limits. It is not real telephony load testing.

## Final A100 run

[GitHub run 46166713874](https://github.com/CalamityStriker/marico_brawler/actions/runs/46166713874) verified NVIDIA A100-SXM4-40GB, CUDA 12.4, PyTorch 2.6.0+cu124, Transformers 4.51.3 and BF16. The A100-hosted application suite passed 115 tests; occupancy and API benchmarks also passed.

A100 loopback measurements: 1,000 reads at 164.58 req/s (p50 182.91 ms, p95 690.13 ms, p99 1,391.71 ms, zero errors); 100 demo orders at 25.99 flows/s (p50 1,280.82 ms, p95 1,967.88 ms, p99 2,025.04 ms, 100/100 persisted, zero errors). These are single-process harness results.

## Pretrained Qwen3-8B evaluation

On 121 fixed synthetic texts across 11 language groups, Qwen3-8B on the A100 reached 90.91% intent accuracy, 90.08% joint intent/slot/language accuracy, 90.91% macro-language intent accuracy, 100% SKU accuracy on SKU cases, 95.45% quantity accuracy, 100% unit accuracy and 100% language echo. Parse p95 was 2,474.67 ms; generated throughput 24.36 tokens/sec. Model load took 9.38 seconds and peak allocated memory was 15.46 GiB.

The translation-preservation gate **failed**: only 7/9 regional cases (77.78%) preserved every locked product/pack/quantity/price token. Gujarati and Malayalam failed closed. The evaluator requires 100%, so the A100 workflow is red for this explicit quality gate, not because the GPU or application tests failed. Keep optional model translation disabled. The application falls back to a configured language-realisation endpoint, or the English policy-authored text when none is set. Machine-readable per-language report: `docs/evidence/a100-run-461667/nlu_gpu_evaluation.json`. Translation fluency still needs native-speaker assessment; this is not speech or field-quality evidence.

## Scope limitations

No live carrier telephony, consent service, audio ASR/TTS benchmark, distributor stock reservation, OMS writes, real human handoff, conversion uplift or ROI was measured. The supplied inventory snapshot is dated 2026-11-20 and is stale against the prototype's three-day freshness SLA.
