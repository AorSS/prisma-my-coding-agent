"""Zero-dependency HTTP Load & Latency Benchmark Tool (RPS, P50/P95/P99) for Prisma."""

from __future__ import annotations

import argparse
import concurrent.futures
import statistics
import time
import urllib.request


def _hit(url: str, timeout: float) -> tuple[bool, float]:
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            resp.read()
            ok = 200 <= resp.status < 400
    except Exception:
        ok = False
    return ok, (time.perf_counter() - t0) * 1000.0


def run_benchmark(url: str, total_requests: int = 100, concurrency: int = 10, timeout: float = 5.0) -> dict:
    t_start = time.perf_counter()
    latencies: list[float] = []
    ok_count = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        futs = [pool.submit(_hit, url, timeout) for _ in range(total_requests)]
        for f in concurrent.futures.as_completed(futs):
            ok, ms = f.result()
            if ok:
                ok_count += 1
            latencies.append(ms)
    elapsed = max(0.001, time.perf_counter() - t_start)
    latencies.sort()
    p50 = statistics.median(latencies) if latencies else 0.0
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0.0
    p99 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.99))] if latencies else 0.0
    return {
        "url": url,
        "requests": total_requests,
        "success": ok_count,
        "errors": total_requests - ok_count,
        "rps": round(total_requests / elapsed, 2),
        "p50_ms": round(p50, 2),
        "p95_ms": round(p95, 2),
        "p99_ms": round(p99, 2),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Prisma HTTP Load Benchmark")
    ap.add_argument("--url", default="http://127.0.0.1:8765/healthz")
    ap.add_argument("--requests", type=int, default=100)
    ap.add_argument("--concurrency", type=int, default=10)
    args = ap.parse_args()
    print(run_benchmark(args.url, total_requests=args.requests, concurrency=args.concurrency))
