#!/usr/bin/env python3
"""Deterministic workload/capacity simulation for a 500k-outlet calling day.

This models concurrent call occupancy only. It is not a telephony, ASR, LLM or
OMS load test. Assumptions are explicit and overrideable from the command line.
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Any

import numpy as np


def simulate(
    attempts: int = 500_000,
    hours: float = 12.0,
    peak_factor: float = 1.8,
    mean_duration_seconds: float = 150.0,
    duration_sigma: float = 0.45,
    utilisation_target: float = 0.70,
    seed: int = 20261128,
) -> dict[str, Any]:
    if attempts <= 0 or hours <= 0 or peak_factor < 1 or mean_duration_seconds <= 0:
        raise ValueError("invalid simulation parameters")
    if not 0 < utilisation_target < 1 or duration_sigma < 0:
        raise ValueError("utilisation must be (0,1), duration sigma must be nonnegative")

    rng = np.random.default_rng(seed)
    seconds = hours * 3600.0
    minutes = max(1, int(round(hours * 60)))
    minute_idx = np.arange(minutes)
    # Smooth, symmetric daytime load curve whose max/min rate ratio is peak_factor.
    phase = (minute_idx + 0.5) / minutes
    weights = 1.0 + (peak_factor - 1.0) * np.sin(np.pi * phase) ** 4
    probabilities = weights / weights.sum()
    arrival_minutes = rng.choice(minutes, size=attempts, replace=True, p=probabilities)
    arrivals = arrival_minutes * 60.0 + rng.uniform(0.0, 60.0, size=attempts)

    # Log-normal durations with the specified arithmetic mean.
    mu = math.log(mean_duration_seconds) - (duration_sigma ** 2) / 2.0
    durations = rng.lognormal(mean=mu, sigma=duration_sigma, size=attempts)
    end_times = arrivals + durations

    # End events (-1) sort before start events (+1) at equal timestamps.
    event_times = np.concatenate((arrivals, end_times))
    event_delta = np.concatenate((np.ones(attempts, dtype=np.int32), -np.ones(attempts, dtype=np.int32)))
    event_order = np.lexsort((event_delta, event_times))
    concurrent = np.cumsum(event_delta[event_order], dtype=np.int64)
    peak_concurrency = int(concurrent.max())
    average_attempt_rate = attempts / seconds
    peak_attempt_rate = average_attempt_rate * peak_factor
    analytical_average_concurrency = average_attempt_rate * mean_duration_seconds
    analytical_peak_concurrency = peak_attempt_rate * mean_duration_seconds
    required_channels_peak = math.ceil(analytical_peak_concurrency / utilisation_target)
    required_channels_simulated = math.ceil(peak_concurrency / utilisation_target)

    minute_counts = np.bincount(arrival_minutes, minlength=minutes)
    peak_minute_rate = float(minute_counts.max() / 60.0)
    return {
        "simulation": "500k_outlet_daily_call_occupancy_v1",
        "seed": seed,
        "assumptions": {
            "unique_outlet_attempts_per_day": attempts,
            "calling_window_hours": hours,
            "intraday_peak_to_average_arrival_rate": peak_factor,
            "mean_channel_occupancy_seconds": mean_duration_seconds,
            "lognormal_duration_sigma": duration_sigma,
            "target_channel_utilisation": utilisation_target,
        },
        "simulated": {
            "max_concurrent_calls": peak_concurrency,
            "peak_minute_arrival_rate_calls_per_second": round(peak_minute_rate, 3),
            "duration_p50_seconds": round(float(np.percentile(durations, 50)), 1),
            "duration_p95_seconds": round(float(np.percentile(durations, 95)), 1),
            "duration_p99_seconds": round(float(np.percentile(durations, 99)), 1),
        },
        "capacity_estimates": {
            "average_arrival_rate_calls_per_second": round(average_attempt_rate, 3),
            "peak_arrival_rate_calls_per_second_assumed": round(peak_attempt_rate, 3),
            "average_concurrency_by_little_law": round(analytical_average_concurrency, 1),
            "peak_concurrency_by_little_law": round(analytical_peak_concurrency, 1),
            "required_channels_at_target_utilisation_analytic": required_channels_peak,
            "required_channels_at_target_utilisation_simulated": required_channels_simulated,
        },
        "scope_note": (
            "Capacity model only. Occupancy duration is assumed, not measured. Does not include retry amplification, "
            "regional carrier limits, ASR/TTS/LLM GPU concurrency, OMS rate limits, or failures. Those require separate tests."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--attempts", type=int, default=500_000)
    parser.add_argument("--hours", type=float, default=12.0)
    parser.add_argument("--peak-factor", type=float, default=1.8)
    parser.add_argument("--mean-duration-seconds", type=float, default=150.0)
    parser.add_argument("--duration-sigma", type=float, default=0.45)
    parser.add_argument("--utilisation", type=float, default=0.70)
    parser.add_argument("--seed", type=int, default=20261128)
    parser.add_argument("--output")
    args = parser.parse_args()
    result = simulate(
        attempts=args.attempts,
        hours=args.hours,
        peak_factor=args.peak_factor,
        mean_duration_seconds=args.mean_duration_seconds,
        duration_sigma=args.duration_sigma,
        utilisation_target=args.utilisation,
        seed=args.seed,
    )
    rendered = json.dumps(result, indent=2)
    print(rendered)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
