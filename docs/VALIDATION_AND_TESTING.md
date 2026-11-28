# Validation, test strategy and reproducible evidence

**Test objective:** validate safety invariants and end-to-end business behaviour, not merely that endpoints return HTTP 200. Tests use the supplied synthetic dataset and never dial real contacts.

## Test layers

| Layer | What it covers | Evidence location |
|---|---|---|
| Data contract | Required columns, unique IDs, foreign keys, 10 × 20 distributor/SKU coverage, nonnegative stock, price/MRP consistency, valid status labels | `tests/test_data.py` |
| Full stock matrix | Each supplied distributor/SKU stock record is resolved against the retailer's mapped distributor; missing/zero/below-MOQ states are checked without network-wide substitution | `tests/test_engine.py` |
| Dialogue state | Identity gate, proactive suggestion accept/decline, product selection, quantity amendment, cross-sell accept/decline, review/read-back/confirmation | `tests/test_engine.py` |
| Adversarial safety | “Yes, but change it” cannot confirm an old basket; pack-size numerals cannot be treated as quantity; multi-SKU utterance validates atomically; no unrecognised SKU line is silently dropped | `tests/test_engine.py` |
| Inventory & pricing | Oversell rejection, stock change between draft and final confirm, MOQ handling, distributor billing price rather than MRP, no box-to-piece guessing | `tests/test_engine.py` |
| Consent & exceptions | Wrong person, DNC stop, callback, complaint, discount refusal, human handoff; automated selling is disabled after handoff | `tests/test_engine.py` |
| Concurrency | Concurrent confirmations for one call create one order; simultaneous turns do not deadlock or mix session state | `tests/test_engine.py`, `tests/test_session_lifecycle.py` |
| Resource lifecycle | Transcript capped at 80 events, active idle expiry at 30 min, closed-session expiry at 5 min, pruning remains safe while a session lock is held, 5,000-session heap/prune case | `tests/test_session_lifecycle.py` |
| Source acceptance | All 19 supplied scenarios CS01–CS19 are replayed against their expected behaviour | `tests/test_scenario_acceptance.py` |
| Surprise evaluation | Six explicit acceptance tests map to the six surprise themes: language switch, out-of-stock, complaint/handoff, quantity amendment, 10-box ambiguity and callback after refusal | `tests/test_surprise_scenarios.py` |
| Simulation boundary | Call start is simulation-only, call plan disables live dialing, and no live dial/dispatch/OMS write route is exposed | `tests/test_api.py` |
| API integration | Health, data quality, call, review and order persistence paths | `tests/test_api.py` |
| NLU and translation guards | Typed parser schema checks, exact SKU tuple validation, protected-token restoration, native-script digit injection rejection, malformed-token rejection | `tests/test_nlu.py` |

## Local result

Latest local run on 2026-11-28:

- **114 tests passed** (`pytest -q`).
- Python compile: `python -m compileall -q app tests scripts`.
- Browser JavaScript syntax: `node --check app/static/app.js`.
- No custom fine-tuning or live telephony is part of this test result.

## Mixed API and order-flow benchmark

Command:

```bash
python scripts/benchmark_api.py \
  --read-requests 1000 --orders 100 --concurrency 48 \
  --output docs/api_benchmark_local.json
```

Latest result (single local Uvicorn worker, loopback HTTP):

| Measure | Result |
|---|---:|
| Mixed reads | 1,000 requests; 343.87 requests/sec |
| Read latency | p50 118.56 ms; p95 220.74 ms; p99 343.63 ms |
| Read errors | 0 |
| End-to-end demo orders | 100; 61.99 flows/sec |
| Order-flow latency | p50 663.22 ms; p95 960.43 ms; p99 1,063.75 ms |
| Persisted orders | 100/100 |
| Order-flow errors | 0 |

These figures characterise a small single-process Python demo under this local harness only. They are not a multi-worker, cluster, carrier, speech or 500k/day benchmark and should not be multiplied into production capacity claims.

## 500,000-attempt occupancy simulation

Command:

```bash
python scripts/scale_simulation.py \
  --attempts 500000 --hours 12 --peak-factor 1.8 \
  --mean-duration-seconds 150 --utilisation 0.70 \
  --seed 20261128 --output docs/scale_simulation_500k.json
```

With 500k attempts over 12 hours, a 1.8× peak-to-average arrival factor, assumed mean occupancy of 150 seconds and 70% target channel utilisation, the model gives 11.574 average attempts/sec, 20.833 assumed peak attempts/sec and 4,465 analytically sized channels. The reproducible random occupancy run observed 2,505 maximum concurrent calls (3,579 channels at 70%). The **4,465 analytic estimate is the more conservative planning number**. Duration is assumed, not measured from real calls. This does not include answer-rate amplification for 500k completed conversations, carrier CPS/trunks, ASR/TTS/model service capacity, OMS rate limits or failures.

## A100 inference evaluation

The permanent GitHub Actions workflow runs the same acceptance suite on the `marico` A100 runner, then evaluates `Qwen/Qwen3-8B` with `--require-cuda` against `tests/fixtures/nlu_eval.jsonl`. It uploads the full report including per-language accuracy, confusion matrix, confidence diagnostics, token throughput, latency and GPU memory. The actual report must be read before claiming the model passed its thresholds. A successful hardware check alone is not an NLU quality result.

## Reproduction

```bash
pip install -r requirements.txt
python -m compileall -q app tests scripts
node --check app/static/app.js
pytest -q
python scripts/benchmark_api.py --read-requests 1000 --orders 100 --concurrency 48
python scripts/scale_simulation.py --attempts 500000 --hours 12 --peak-factor 1.8 --mean-duration-seconds 150 --utilisation 0.70 --seed 20261128
```
