# A100 runner, pretrained NLU and benchmark validation

## Hardware and software

GitHub Actions run [46166713874](https://github.com/CalamityStriker/marico_brawler/actions/runs/46166713874) ran the second-pass revision on the self-hosted GPU runner:

- GPU: NVIDIA A100-SXM4-40GB; PyTorch reported 39.38 GiB total device memory.
- CUDA 12.4; PyTorch 2.6.0+cu124; Transformers 4.51.3; BF16 supported.
- Qwen/Qwen3-8B load time: 9.38 seconds; peak allocated GPU memory: 15.46 GiB.

## Application and API validation

- Hosted CPU acceptance suite: **115 passed**, zero failures.
- A100-hosted application/adversarial/stock-matrix suite: **115 passed**, zero failures.
- Python compilation and browser JavaScript syntax checks passed.
- Seeded 500,000-attempt occupancy simulation: 2,505 simulated maximum concurrent calls; 4,465 analytic channels at 70% utilisation, assuming a 12-hour window, 1.8× peak factor and 150-second mean occupancy.
- A100-hosted single-process loopback benchmark: 1,000 mixed reads at **164.58 requests/sec** (p50 182.91 ms, p95 690.13 ms, p99 1,391.71 ms), zero errors; 100 demo order flows at **25.99 flows/sec** (p50 1,280.82 ms, p95 1,967.88 ms, p99 2,025.04 ms), zero errors and 100/100 persisted.

These are single-process prototype measurements, not distributed API, carrier or production capacity results.

## Qwen3-8B synthetic text-NLU result

The fixed synthetic holdout contained 121 utterances across 11 language groups:

| Measure | Result | Gate |
|---|---:|---|
| Parse success | 100.00% | Diagnostic |
| Intent accuracy | 90.91% | ≥85% — pass |
| Joint intent + slot + language accuracy | 90.08% | ≥70% — pass |
| Macro-language intent accuracy | 90.91% | ≥75% — pass |
| Preferred-language echo | 100.00% | ≥90% — pass |
| SKU accuracy on SKU cases | 100.00% | Diagnostic |
| Quantity accuracy on quantity cases | 95.45% | Diagnostic |
| Quantity-unit accuracy | 100.00% | Diagnostic |
| Output generation throughput | 24.36 tokens/sec | Diagnostic |
| Parse latency | p50 1,951.98 ms; p95 2,474.67 ms | Diagnostic |

Per-language intent accuracy ranged from **72.73% (Assamese)** to 100% (English, Kannada, Marathi and Odia). The holdout is synthetic text, not field speech, ASR errors or accent variation.

## Translation integrity gate — NOT PASSED

Nine regional translation-preservation cases were tested. Only **7/9 (77.78%)** preserved every locked product, pack, quantity and price token. Gujarati and Malayalam translations failed closed (no translation returned) because the model did not reproduce all protected tokens exactly. The evaluator requires 100% protected-slot integrity, so the model-quality step correctly exited non-zero. Overall intent/slot metrics passed; the combined language + translation admission gate did not.

The application rejects unsafe/partial translations and falls back to the configured language-realisation endpoint; when no endpoint is configured, it returns the English policy-authored text. The optional model remains disabled by default. Do not enable local model translation as a production default until protected-slot integrity is 100% and native speakers review fluency.

## Evaluation and training policy

This is pretrained inference evaluation, not custom fine-tuning. The challenge files contain no real, consented call audio or adequately sized independently reviewed utterance corpus; fine-tuning on the small synthetic samples would risk overfitting. Mechanical token integrity is not BLEU/COMET or human preference evaluation. Native-speaker review remains mandatory.

## Operational boundary

No real calls, carrier CPS/trunks, streaming ASR/TTS quality, live stock reservation, distributor dispatch, OMS writes, human-agent routing or field conversion uplift were tested. The 500k/day simulation excludes retry amplification, carrier limits, speech/model concurrency and OMS rate limits.

Machine-readable evidence is in `docs/evidence/a100-run-461667/`.
