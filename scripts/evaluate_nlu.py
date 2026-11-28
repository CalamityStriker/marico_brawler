#!/usr/bin/env python3
"""Evaluate the optional local NLU on a fixed, reproducible multilingual holdout set."""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import time
from collections import Counter, defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
# Make direct invocation independent of cwd and PYTHONPATH (including CI runners).
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.data import Dataset
from app.nlu import LocalIntentParser


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    index = (len(values) - 1) * q
    lo, hi = int(index), min(int(index) + 1, len(values) - 1)
    frac = index - lo
    return round(values[lo] * (1 - frac) + values[hi] * frac, 2)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="Qwen/Qwen3-8B")
    parser.add_argument("--fixture", default=str(ROOT / "tests/fixtures/nlu_eval.jsonl"))
    parser.add_argument("--output", default=str(ROOT / "docs/nlu_gpu_evaluation.json"))
    parser.add_argument("--require-cuda", action="store_true")
    args = parser.parse_args()
    if args.model:
        import os
        os.environ["MARICO_NLU_MODEL"] = args.model

    import torch
    gpu = torch.cuda.is_available()
    if args.require_cuda and not gpu:
        raise SystemExit("CUDA is required for this evaluation, but torch.cuda.is_available() is false")
    gpu_info = None
    if gpu:
        gpu_info = {
            "name": torch.cuda.get_device_name(0),
            "memory_total_gib": round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 2),
            "cuda_version": torch.version.cuda,
        }

    data = Dataset(ROOT)
    nlu = LocalIntentParser(data)
    if not nlu.enabled:
        raise SystemExit("Set MARICO_NLU_MODEL or pass --model to enable the model")
    load_started = time.perf_counter()
    nlu._load()
    model_load_seconds = nlu.load_seconds or (time.perf_counter() - load_started)
    # One untimed warm-up absorbs CUDA context, allocator and first-kernel setup.
    nlu.parse("Add 2 Parachute 500 ml pieces", "English")
    if gpu:
        torch.cuda.reset_peak_memory_stats()
    cases = [json.loads(line) for line in Path(args.fixture).read_text(encoding="utf-8").splitlines() if line.strip()]
    confusion: dict[str, Counter] = defaultdict(Counter)
    intent_ok = sku_total = sku_ok = qty_total = qty_ok = 0
    unit_total = unit_ok = language_total = language_ok = 0
    joint_ok = parse_successes = 0
    per_language: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "intent_correct": 0, "joint_correct": 0, "language_correct": 0})
    confidence_scores: list[float] = []
    joint_outcomes: list[int] = []
    latencies: list[float] = []
    generated_tokens = input_tokens = 0
    inference_seconds = 0.0
    failures: list[dict] = []

    for index, case in enumerate(cases):
        start = time.perf_counter()
        try:
            actual = nlu.parse(case["utterance"], case.get("language", "English"))
        except Exception as exc:
            actual = None
            failures.append({"index": index, "utterance": case["utterance"], "error": f"{type(exc).__name__}: {exc}"})
        latencies.append((time.perf_counter() - start) * 1000)
        metrics = nlu.last_metrics
        generated_tokens += int(metrics.get("output_tokens", 0))
        input_tokens += int(metrics.get("input_tokens", 0))
        inference_seconds += float(metrics.get("inference_seconds", 0.0))
        predicted_intent = actual["intent"] if actual else "model_error"
        expected_intent = case["intent"]
        confusion[expected_intent][predicted_intent] += 1
        intent_match = predicted_intent == expected_intent
        intent_ok += int(intent_match)
        parse_successes += int(actual is not None)
        language = case.get("language", "English")
        language_total += 1
        language_match = bool(actual and actual.get("language") == language)
        language_ok += int(language_match)
        unit_match = True
        if "quantity_unit" in case:
            unit_total += 1
            unit_match = bool(actual and actual.get("quantity_unit") == case["quantity_unit"])
            unit_ok += int(unit_match)
        sku_match = True
        if "sku_id" in case:
            sku_total += 1
            sku_match = bool(actual and actual.get("sku_id") == case["sku_id"])
            sku_ok += int(sku_match)
        qty_match = True
        if "quantity" in case:
            qty_total += 1
            qty_match = bool(actual and actual.get("quantity") == case["quantity"])
            qty_ok += int(qty_match)
        joint_match = intent_match and sku_match and qty_match and unit_match and language_match
        confidence = float(actual.get("confidence", 0.0)) if actual else 0.0
        confidence_scores.append(max(0.0, min(1.0, confidence)))
        joint_outcomes.append(int(joint_match))
        joint_ok += int(joint_match)
        per_language[language]["total"] += 1
        per_language[language]["intent_correct"] += int(intent_match)
        per_language[language]["joint_correct"] += int(joint_match)
        per_language[language]["language_correct"] += int(language_match)
        if not (intent_match and sku_match and qty_match and unit_match and language_match):
            failures.append({
                "index": index,
                "utterance": case["utterance"],
                "expected": {k: case[k] for k in ("intent", "sku_id", "quantity", "quantity_unit") if k in case},
                "expected_language": language,
                "actual": {k: actual.get(k) for k in ("intent", "sku_id", "quantity", "quantity_unit", "language", "confidence")} if actual else None,
            })

    total = len(cases)
    # Reliability diagnostics for the model's self-reported confidence. These
    # are not a probability calibration guarantee; they show whether the chosen
    # admission threshold is useful on this labelled synthetic holdout.
    confidence_bins = []
    ece = 0.0
    for bin_index in range(10):
        lower, upper = bin_index / 10, (bin_index + 1) / 10
        members = [
            i for i, confidence in enumerate(confidence_scores)
            if lower <= confidence < upper or (bin_index == 9 and confidence == 1.0)
        ]
        if members:
            mean_confidence = statistics.mean(confidence_scores[i] for i in members)
            observed_accuracy = statistics.mean(joint_outcomes[i] for i in members)
            ece += len(members) / max(1, total) * abs(mean_confidence - observed_accuracy)
        else:
            mean_confidence = observed_accuracy = None
        confidence_bins.append({
            "interval": [round(lower, 1), round(upper, 1)],
            "count": len(members),
            "mean_reported_confidence": round(mean_confidence, 4) if mean_confidence is not None else None,
            "observed_joint_accuracy": round(observed_accuracy, 4) if observed_accuracy is not None else None,
        })
    confidence_threshold = nlu.confidence_threshold
    accepted = [i for i, score in enumerate(confidence_scores) if score >= confidence_threshold]
    confidence_reliability = {
        "source": "model_self_reported_confidence_not_calibrated_probability",
        "threshold": confidence_threshold,
        "accepted_coverage": round(len(accepted) / max(1, total), 4),
        "accepted_joint_accuracy": round(statistics.mean(joint_outcomes[i] for i in accepted), 4) if accepted else None,
        "brier_score_on_joint_correctness": round(statistics.mean((confidence_scores[i] - joint_outcomes[i]) ** 2 for i in range(total)), 4) if total else None,
        "expected_calibration_error_10_bins": round(ece, 4),
        "bins": confidence_bins,
    }
    translation_cases = []
    translation_latencies: list[float] = []
    translation_protected = 0
    # Exercise the preferred-language response layer for every regional language
    # in the supplied retailer master. Locked values ensure SKU/pack/price/qty
    # survive model generation unchanged; language fluency is reviewed separately.
    sample_response = (
        "Please review Parachute Coconut Oil 500 ml x 12. "
        "Estimated distributor billing value ₹1,250. Shall I confirm this demo order?"
    )
    for language in (
        "Tamil", "Gujarati", "Marathi", "Telugu", "Kannada", "Malayalam",
        "Bengali", "Odia", "Assamese",
    ):
        started = time.perf_counter()
        try:
            translated = nlu.translate_text(sample_response, language)
            error = None
        except Exception as exc:
            translated = None
            error = f"{type(exc).__name__}: {exc}"
        translation_latencies.append((time.perf_counter() - started) * 1000)
        passed = bool(
            translated
            and "Parachute Coconut Oil" in translated
            and "500 ml" in translated
            and "12" in translated
            and "₹1,250" in translated
        )
        translation_protected += int(passed)
        translation_cases.append({
            "language": language,
            "available": bool(translated),
            "protected_slots_preserved": passed,
            "translation": translated,
            "error": error,
            "metrics": dict(nlu.last_metrics),
        })

    result = {
        "model": nlu.model_name,
        "device": "cuda" if gpu else "cpu",
        "gpu": gpu_info,
        "model_load_seconds": round(model_load_seconds, 2),
        "peak_gpu_memory_allocated_gib": round(torch.cuda.max_memory_allocated() / 1024**3, 2) if gpu else None,
        "peak_gpu_memory_reserved_gib": round(torch.cuda.max_memory_reserved() / 1024**3, 2) if gpu else None,
        "fixture": str(Path(args.fixture).relative_to(ROOT)) if Path(args.fixture).is_relative_to(ROOT) else str(args.fixture),
        "sample_count": total,
        "parse_success_rate": round(parse_successes / total, 4) if total else 0,
        "intent_accuracy": round(intent_ok / total, 4) if total else 0,
        "sku_accuracy_on_sku_cases": round(sku_ok / sku_total, 4) if sku_total else None,
        "quantity_accuracy_on_quantity_cases": round(qty_ok / qty_total, 4) if qty_total else None,
        "quantity_unit_accuracy_on_unit_cases": round(unit_ok / unit_total, 4) if unit_total else None,
        "preferred_language_echo_accuracy": round(language_ok / language_total, 4) if language_total else None,
        "joint_accuracy": round(joint_ok / total, 4) if total else 0,
        "macro_language_intent_accuracy": round(statistics.mean(v["intent_correct"] / v["total"] for v in per_language.values()), 4) if per_language else 0,
        "macro_language_joint_accuracy": round(statistics.mean(v["joint_correct"] / v["total"] for v in per_language.values()), 4) if per_language else 0,
        "confidence_reliability": confidence_reliability,
        "per_language": {
            language: {
                "samples": values["total"],
                "intent_accuracy": round(values["intent_correct"] / values["total"], 4),
                "joint_accuracy_including_language_echo": round(values["joint_correct"] / values["total"], 4),
                "language_echo_accuracy": round(values["language_correct"] / values["total"], 4),
            }
            for language, values in sorted(per_language.items())
        },
        "translation_evaluation": {
            "regional_languages": len(translation_cases),
            "protected_slot_integrity_count": translation_protected,
            "protected_slot_integrity_rate": round(translation_protected / len(translation_cases), 4) if translation_cases else 0,
            "latency_ms": {
                "mean": round(statistics.mean(translation_latencies), 2) if translation_latencies else None,
                "p50": percentile(translation_latencies, 0.50),
                "p95": percentile(translation_latencies, 0.95),
                "p99": percentile(translation_latencies, 0.99),
            },
            "cases": translation_cases,
            "quality_note": "Protected-value integrity is mechanically checked. Linguistic fluency still requires native-speaker review; this is not a BLEU/COMET or human preference score.",
        },
        "latency_ms": {
            "mean": round(statistics.mean(latencies), 2) if latencies else None,
            "p50": percentile(latencies, 0.50),
            "p95": percentile(latencies, 0.95),
            "p99": percentile(latencies, 0.99),
        },
        "tokens": {
            "input_total": input_tokens,
            "output_total": generated_tokens,
            "output_tokens_per_second": round(generated_tokens / inference_seconds, 2) if inference_seconds else None,
        },
        "confusion_matrix": {k: dict(v) for k, v in sorted(confusion.items())},
        "failures": failures,
        "notes": [
            "Fixed synthetic multilingual utterance holdout; not representative of field speech or ASR noise.",
            "No custom fine-tuning was performed. This measures pretrained-model extraction and template translation only.",
            "Intent/slot evaluation is a fixed synthetic holdout, not field ASR or accent evidence. Translation slots are mechanically protected; fluency needs native-speaker review.",
            "Model output is advisory typed NLU/translation. Application policy, catalogue validation, stock, pricing and order confirmation remain deterministic.",
        ],
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "model", "device", "gpu", "sample_count", "parse_success_rate", "intent_accuracy",
        "sku_accuracy_on_sku_cases", "quantity_accuracy_on_quantity_cases",
        "quantity_unit_accuracy_on_unit_cases", "preferred_language_echo_accuracy",
        "joint_accuracy", "macro_language_intent_accuracy", "macro_language_joint_accuracy",
        "per_language", "confidence_reliability", "latency_ms", "translation_evaluation",
    )}, indent=2))
    print(f"Detailed report: {out}")
    # Do not silently ship a low-quality parser. Thresholds are explicit and evaluable.
    translation_ok = result["translation_evaluation"]["protected_slot_integrity_rate"] == 1.0
    language_echo_ok = result["preferred_language_echo_accuracy"] >= 0.90
    macro_intent_ok = result["macro_language_intent_accuracy"] >= 0.75
    return 0 if (
        result["intent_accuracy"] >= 0.85
        and result["joint_accuracy"] >= 0.70
        and macro_intent_ok
        and language_echo_ok
        and translation_ok
    ) else 2


if __name__ == "__main__":
    raise SystemExit(main())
