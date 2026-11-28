# Model selection, GPU use and training decision

**Decision:** use a pretrained multilingual instruction model for constrained intent/slot interpretation and policy-authored response translation; do **not** fine-tune on the supplied challenge data.

## Why this is the right model boundary

The commercial decisions in this task are not open-ended generation problems. Retailer identity, DNC, SKU validity, pack size, distributor mapping, stock, MOQ, billing price, order arithmetic and explicit confirmation must be deterministic and auditable. The optional model is limited to two bounded tasks:

1. **Intent and slot candidates:** identify a likely intent, catalogue candidate and explicitly stated quantity/unit from a free-form utterance. Returned SKU candidates are checked against the exact product catalogue tuple before they can be used.
2. **Response translation:** translate trusted policy-authored response text into the selected regional language while opaque tokens protect retailer/product names, SKUs, pack sizes, quantities, dates, currency and order references. The translation is rejected if protected tokens are missing/duplicated, if native-script digits are invented, or if malformed lock markers remain.

The model cannot check stock, invent a price, approve a discount, reserve inventory, choose a final quantity, confirm identity, decide consent, or create an order. A generated `confirm_order` intent is descriptive only; order persistence still requires the deterministic read-back state and a separate retailer affirmative response.

## Selected pretrained model

- **Model:** `Qwen/Qwen3-8B` (8.2B parameters; Apache-2.0 model licence per the model card).
- **Runtime:** Transformers 4.51.3, Accelerate 1.6.0, PyTorch 2.6.0 + CUDA 12.4.
- **A100 mode:** BF16 when the CUDA device supports it; otherwise FP16 on CUDA. CPU fallback is possible for development, but the acceptance benchmark requires CUDA on the `marico` runner.
- **Generation:** deterministic decoding (`do_sample=False`), Qwen3 non-thinking chat-template mode, bounded token budget and a serialised local inference lock. The local lock protects correctness in the single-process prototype; it is not the target for high-concurrency production serving.
- **Production serving direction:** a separate, continuously batched vLLM/TGI-style inference pool with request deadlines, per-language routing, queue admission control and fixed model/version rollouts. The orchestrator should not hold a telephony media thread while waiting indefinitely for model inference.

The A100 runner previously reported NVIDIA A100-SXM4-40GB, 40,960 MiB and driver 550.90.07. The revised A100 job will validate the GPU stack, run the full current acceptance suite, evaluate this model against the fixed holdout and publish its detailed machine-readable report.

## Why no custom fine-tuning is performed

The challenge pack has 100 fictional retailers, 20 products, 1,000 purchase-history rows and 19 scripted scenarios. It does not provide real call audio, human transcripts, reviewed ASR output, intent/slot labels at utterance level, native-speaker quality judgements, or a representative train/validation/test split. Fine-tuning on hand-written paraphrases of this small synthetic pack would risk memorising the demonstration language and overfitting to the exact scenarios. It would not establish accuracy on real accents, background noise, code-switching, interruptions or unseen retailers.

The right next investment is **data collection and evaluation**, not weight updates. Before fine-tuning, Marico would need consented and governed audio/transcript samples, reviewed intent/slot labels, explicit ambiguity and refusal examples, independent language-expert annotation, leakage-resistant splits by retailer/time/market, and a robust external test set. Compare the pretrained baseline to fine-tuned candidates on the same frozen test set; promote a tuned model only when it improves the pre-agreed safety/quality metrics without regressing any language group.

## Evaluation design

`scripts/evaluate_nlu.py` evaluates a fixed synthetic set of 121 examples balanced across 11 supplied language groups and 11 utterance classes. It reports:

- parse success, overall intent accuracy and macro-language intent accuracy;
- SKU, quantity and quantity-unit accuracy on examples where those slots are labelled;
- language echo accuracy and joint accuracy (intent + applicable slots + language);
- per-language metrics and an intent confusion matrix;
- request latency p50/p95/p99, input/output tokens, output tokens/sec, model-load time and peak allocated/reserved GPU memory;
- self-reported confidence coverage, accepted-set accuracy, Brier score and 10-bin ECE. These are diagnostic measures; the model's confidence field is not treated as a calibrated probability;
- nine regional response-translation integrity checks. These establish preservation of protected commercial values, not naturalness or human preference.

The evaluator fails the A100 job unless intent accuracy ≥0.85, joint accuracy ≥0.70, macro-language intent accuracy ≥0.75, language echo ≥0.90 and protected-value translation integrity is 100%. These are prototype admission gates, not claims of field accuracy. The holdout is synthetic and text-only; it does not establish speech recognition quality or native-speaker fluency.

## Voice stack reality

The browser prototype uses the browser's Web Speech APIs where available, with typed-text fallback. This is not a deployed streaming ASR/TTS stack and is not a phone-call integration. The A100 task in this build evaluates multilingual text NLU and policy-text translation. Production speech work requires approved carrier media, real (consented) audio, streaming ASR, interruption/barge-in, Indian language/accent evaluation, natural low-latency TTS and safe fallbacks. Do not train an ASR/TTS model without representative audio and verified transcripts.

## Model governance

Pin model and library versions, record model revision/hash in every report, review the upstream licence and acceptable-use terms before commercial use, do not log raw phone/PII content, redact transcripts, restrict model network access, and keep a kill switch that returns the dialogue to deterministic templates. The production release must repeat evaluation after every model, prompt, tokenizer, quantisation or serving change.
