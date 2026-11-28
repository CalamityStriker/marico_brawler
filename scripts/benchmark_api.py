#!/usr/bin/env python3
"""Reproducible HTTP benchmark for mixed reads and simulated order journeys.

This is a single-process prototype benchmark, not a production-scale load test.
It starts a local Uvicorn server and measures real HTTP requests over loopback.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import statistics
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import httpx
import uvicorn


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * p)))
    return ordered[index]


def summarise(values: list[float]) -> dict[str, float]:
    return {
        "count": len(values),
        "p50_ms": round(percentile(values, 0.50) * 1000, 2),
        "p95_ms": round(percentile(values, 0.95) * 1000, 2),
        "p99_ms": round(percentile(values, 0.99) * 1000, 2),
        "mean_ms": round(statistics.fmean(values) * 1000, 2) if values else 0.0,
    }


def reserve_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--read-requests", type=int, default=500)
    parser.add_argument("--orders", type=int, default=50)
    parser.add_argument("--concurrency", type=int, default=32)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if min(args.read_requests, args.orders, args.concurrency) <= 0:
        parser.error("read-requests, orders and concurrency must be positive")

    with tempfile.TemporaryDirectory(prefix="marico-bench-") as tmp:
        os.environ["MARICO_DB_PATH"] = str(Path(tmp) / "benchmark.sqlite3")
        # A script launched from scripts/ does not automatically put the project
        # root at sys.path[0]; import the FastAPI object explicitly and pass it.
        import sys
        project_root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(project_root))
        from app.main import app

        port = reserve_port()
        config = uvicorn.Config(
            app, host="127.0.0.1", port=port,
            log_level="error", access_log=False, workers=1,
        )
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                if httpx.get(base + "/health", timeout=1, trust_env=False).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            server.should_exit = True
            raise RuntimeError("Uvicorn failed to start within 30 seconds")

        read_paths = [
            "/health", "/api/dashboard", "/api/call-plan",
            "/api/retailers?q=Chennai", "/api/data-quality",
            "/api/retailers/R002/context", "/api/scenarios",
        ]
        read_latencies: list[float] = []
        read_latencies_by_path: dict[str, list[float]] = {path: [] for path in read_paths}
        read_errors: list[str] = []
        lock = threading.Lock()
        thread_local = threading.local()
        clients: list[httpx.Client] = []

        def client_for_thread() -> httpx.Client:
            client = getattr(thread_local, "client", None)
            if client is None:
                client = httpx.Client(timeout=30, trust_env=False, limits=httpx.Limits(max_keepalive_connections=8, max_connections=16))
                thread_local.client = client
                with lock:
                    clients.append(client)
            return client

        def read_task(index: int) -> None:
            path = read_paths[index % len(read_paths)]
            start = time.perf_counter()
            try:
                response = client_for_thread().get(base + path)
                elapsed = time.perf_counter() - start
                if response.status_code != 200:
                    error = f"GET {path}: HTTP {response.status_code}"
                    with lock: read_errors.append(error)
                with lock:
                    read_latencies.append(elapsed)
                    read_latencies_by_path[path].append(elapsed)
            except Exception as exc:
                with lock: read_errors.append(f"GET {path}: {type(exc).__name__}: {exc}")

        read_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futures = [pool.submit(read_task, i) for i in range(args.read_requests)]
            for future in as_completed(futures):
                future.result()
        read_duration = time.perf_counter() - read_start

        flow_latencies: list[float] = []
        flow_errors: list[str] = []

        def order_flow(index: int) -> None:
            start = time.perf_counter()
            try:
                client = client_for_thread()
                started = client.post(base + "/api/calls", json={"retailer_id": "R002"})
                if started.status_code != 200:
                    raise RuntimeError(f"start call returned {started.status_code}: {started.text}")
                call_id = started.json()["call_id"]
                steps = [
                    ("/message", {"message": "Yes, this is the retailer"}),
                    ("/message", {"message": "P001 5 pieces"}),
                    ("/review", None),
                ]
                for suffix, payload in steps:
                    response = client.post(
                        base + f"/api/calls/{call_id}{suffix}",
                        json=payload,
                    )
                    if response.status_code != 200:
                        raise RuntimeError(f"{suffix} returned {response.status_code}: {response.text}")
                confirmed = client.post(
                    base + f"/api/calls/{call_id}/message",
                    json={"message": "yes confirm"},
                )
                if confirmed.status_code != 200 or confirmed.json()["state"].get("order_id") is None:
                    raise RuntimeError(f"confirmation did not capture a demo order: {confirmed.text}")
                elapsed = time.perf_counter() - start
                with lock: flow_latencies.append(elapsed)
            except Exception as exc:
                with lock: flow_errors.append(f"flow {index}: {type(exc).__name__}: {exc}")

        flow_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futures = [pool.submit(order_flow, i) for i in range(args.orders)]
            for future in as_completed(futures):
                future.result()
        flow_duration = time.perf_counter() - flow_start

        order_count = client_for_thread().get(base + "/api/orders").json()["count"]
        server.should_exit = True
        thread.join(timeout=10)
        for client in clients:
            client.close()

        result: dict[str, Any] = {
            "benchmark": "marico_local_http_api_v1",
            "scope_note": "Single-process loopback benchmark; not a production cluster or telephony load test.",
            "configuration": {
                "read_requests": args.read_requests,
                "end_to_end_demo_orders": args.orders,
                "worker_concurrency": args.concurrency,
                "uvicorn_workers": 1,
            },
            "read_api": {
                **summarise(read_latencies),
                "per_endpoint": {path: summarise(values) for path, values in read_latencies_by_path.items()},
                "wall_time_seconds": round(read_duration, 3),
                "throughput_requests_per_second": round(len(read_latencies) / read_duration, 2),
                "errors": len(read_errors),
                "first_errors": read_errors[:5],
            },
            "end_to_end_demo_order_flow": {
                **summarise(flow_latencies),
                "wall_time_seconds": round(flow_duration, 3),
                "throughput_orders_per_second": round(len(flow_latencies) / flow_duration, 2),
                "errors": len(flow_errors),
                "first_errors": flow_errors[:5],
                "persisted_demo_orders": order_count,
            },
            "correctness": {
                "expected_orders": args.orders,
                "all_orders_persisted": order_count == args.orders,
                "all_requests_successful": not read_errors and not flow_errors,
            },
        }
        print(json.dumps(result, indent=2))
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return 0 if result["correctness"]["all_orders_persisted"] and result["correctness"]["all_requests_successful"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
