# A100 runner and pretrained-model validation

## Confirmed device and runtime

The current second-pass A100 workflow confirmed:

- GPU: NVIDIA A100-SXM4-40GB
- PyTorch: 2.6.0+cu124
- CUDA runtime: 12.4
- Transformers: 4.51.3
- BF16 supported: true
- Reported available device memory: 39.38 GiB

## Second-pass application and benchmark results

- The hosted CPU job passed the full acceptance suite.
- The A100 job passed the application, adversarial, scenario and full stock-matrix suite.
- The seeded 500,000-attempt occupancy simulation completed. It models 2,505 maximum observed concurrent channels and 4,465 analytic channels at 70% target utilisation, assuming a 150-second mean occupancy; this is not a carrier test.
- The A100-hosted loopback benchmark completed 1,000 mixed reads at 166.34 requests/sec with zero errors, and 100 demo order flows at 19.21 flows/sec with zero errors; all 100 demo orders persisted. Latencies were higher than the local benchmark and are reported separately in the benchmark JSON. These measurements are for a single-process harness, not production telephony or clustered API throughput.

## Qwen3-8B evaluation attempts

- Run `46165333615` installed the pretrained model dependencies and verified the A100, but the evaluator failed because direct script invocation could not import the application package. The project-root import path was fixed.
- Run `46165876470` loaded the Qwen/Qwen3-8B checkpoint on the A100 and reached the model warm-up call. It then exposed a parser defect: `LocalIntentParser._parse_json` was missing its `@staticmethod` decorator, causing an instance-call TypeError. The failure was in application parser code, not a CUDA or checkpoint-load error.
- The parser method has now been fixed, and a regression test verifies instance invocation on both valid JSON and non-JSON output. The local test suite now has 115 passing tests.
- A fresh A100 evaluation is being run against the corrected revision. Do not claim model accuracy, per-language quality, translation success or inference throughput until its JSON report is produced and reviewed.

## Evaluation and training policy

The evaluation uses a fixed, synthetic 121-example multilingual holdout (11 languages × 11 classes) plus nine protected-slot translation cases. The model is advisory only: deterministic commercial validation remains authoritative. Custom fine-tuning is not justified by the supplied data because it includes no real call audio and lacks an adequately sized independently labelled utterance corpus; training on the small synthetic dialogue set would risk overfitting.

## Operational boundary

The browser demo does not place carrier calls, and orders are persisted only to the demo SQLite store. Real carrier telephony, ASR/TTS field quality, live distributor inventory reservation, OMS writes, human-agent routing and production-scale call throughput remain out of scope.
