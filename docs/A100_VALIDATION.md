# A100 runner and pretrained-model validation

The repository's self-hosted Actions runner is named and labelled `marico`.

## Confirmed hardware

A prior successful allocation reported:

- GPU: NVIDIA A100-SXM4-40GB
- VRAM: 40,960 MiB
- Driver: 550.90.07
- Runner name: `marico`

Hardware visibility and the full application suite have previously passed on this runner. The current workflow extends that check to a CUDA-backed pretrained-model evaluation.

## Current A100 workload

1. Set up Python 3.11 and install the application requirements.
2. Install `requirements-gpu.txt` (PyTorch 2.6.0+cu124, Transformers 4.51.3, Accelerate 1.6.0).
3. Assert CUDA is visible, the selected device is an A100 and BF16 capability is reported.
4. Run the full application/adversarial/scenario suite.
5. Re-run the fixed 500,000-attempt occupancy simulation and 1,000-read/100-order local benchmark on the runner.
6. Load `Qwen/Qwen3-8B` on CUDA and evaluate 121 fixed synthetic examples, plus nine protected-slot translation checks. The evaluator emits per-language quality, intent/slot accuracy, latency, token throughput, peak GPU memory and confidence-reliability diagnostics. It exits nonzero if the predeclared thresholds are not met.
7. Upload test, benchmark, scale and NLU JSON reports as an Actions artifact.

Run by pushing a commit message containing `A100` or by manual workflow dispatch. See `.github/workflows/ci.yml` and [MODEL_SELECTION_AND_TRAINING.md](MODEL_SELECTION_AND_TRAINING.md).

## Interpretation

The A100 is justified here for **pretrained multilingual inference evaluation**, not for training on the challenge data. The synthetic pack provides no real call audio and too few independently labelled utterances for credible custom fine-tuning. The model may propose intents/slots and translate policy-approved text only. It cannot authorise commercial facts or submit orders. The in-process lock is only a safe prototype mechanism; production should use a separately batched inference service and test its queue/latency/cost limits.

Do not interpret GPU visibility or test-suite success as speech quality, native fluency, model accuracy, or 500k-call capacity. Those must be read from their own benchmark artefacts and validated with native-speaker and field data.
