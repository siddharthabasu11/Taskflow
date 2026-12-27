import csv
import math
import statistics
import subprocess
import time
import uuid

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from worker_scaling import (
    authenticate,
    scale_workers,
    BASE_URL,
    NAMESPACE
)


JOB_COUNT = 1000
CONCURRENCY = 20
WORKER_COUNTS = [1, 3, 5]
TRIALS = 3
TASK_SECONDS = 0.01

OUTPUT = Path(__file__).parent / "stress_results.csv"


def query_database(sql):
    return subprocess.check_output(
        [
            "kubectl", "exec", "-n", NAMESPACE,
            "postgres-0", "--",
            "psql", "-U", "taskflow",
            "-d", "taskflow", "-Atc", sql
        ],
        text=True
    ).strip()


def percentile(values, p):
    ordered = sorted(values)
    index = math.ceil(len(ordered) * p) - 1
    return ordered[max(0, index)]


def run_trial(client, workers, trial):
    prefix = f"stress-{uuid.uuid4().hex}-"
    start = time.perf_counter()

    def submit(i):
        request_start = time.perf_counter()

        response = client.post(
            "/jobs",
            json={
                "name": f"{prefix}{i}",
                "task_type": "sleep",
                "payload": {"seconds": TASK_SECONDS},
                "priority": 0,
                "max_retries": 0
            }
        )

        response.raise_for_status()

        return time.perf_counter() - request_start

    with ThreadPoolExecutor(
        max_workers=CONCURRENCY
    ) as executor:
        latencies = list(
            executor.map(submit, range(JOB_COUNT))
        )

    submission_time = time.perf_counter() - start

    print(
        f"Submitted {JOB_COUNT} jobs "
        f"in {submission_time:.2f}s",
        flush=True
    )

    while True:
        output = query_database(
            f"""
            SELECT
                COUNT(*),
                COUNT(*) FILTER (
                    WHERE status = 'completed'
                ),
                COUNT(*) FILTER (
                    WHERE status = 'failed'
                ),
                COUNT(*) FILTER (
                    WHERE status = 'completed'
                    AND retries = 0
                    AND result->>'duration' = '0.01'
                )
            FROM jobs
            WHERE name LIKE '{prefix}%';
            """
        )

        total, completed, failed, valid = map(
            int, output.split("|")
        )

        if failed:
            raise RuntimeError(
                f"{failed} benchmark jobs failed"
            )

        if total == JOB_COUNT and completed == JOB_COUNT:
            if valid != JOB_COUNT:
                raise RuntimeError(
                    "Unexpected job results"
                )
            break

        if time.perf_counter() - start > 300:
            raise TimeoutError("Stress test timed out")

        time.sleep(0.25)

    elapsed = time.perf_counter() - start

    result = {
        "workers": workers,
        "trial": trial,
        "jobs": JOB_COUNT,
        "concurrency": CONCURRENCY,
        "task_seconds": TASK_SECONDS,
        "submission_seconds": round(submission_time, 4),
        "elapsed_seconds": round(elapsed, 4),
        "throughput": round(JOB_COUNT / elapsed, 4),
        "api_p50_ms": round(
            percentile(latencies, 0.50) * 1000, 2
        ),
        "api_p95_ms": round(
            percentile(latencies, 0.95) * 1000, 2
        ),
        "api_p99_ms": round(
            percentile(latencies, 0.99) * 1000, 2
        )
    }

    print(
        f"Workers={workers} | Trial={trial} | "
        f"Time={elapsed:.2f}s | "
        f"Throughput={result['throughput']:.2f}/s | "
        f"API p95={result['api_p95_ms']:.2f}ms",
        flush=True
    )

    return result


def main():
    results = []

    try:
        with httpx.Client(
            base_url=BASE_URL,
            timeout=30,
            limits=httpx.Limits(
                max_connections=CONCURRENCY,
                max_keepalive_connections=CONCURRENCY
            )
        ) as client:

            authenticate(client)

            with OUTPUT.open("w", newline="") as file:
                writer = None

                for workers in WORKER_COUNTS:
                    scale_workers(workers)

                    for trial in range(1, TRIALS + 1):
                        result = run_trial(
                            client, workers, trial
                        )

                        results.append(result)

                        if writer is None:
                            writer = csv.DictWriter(
                                file,
                                fieldnames=list(result)
                            )
                            writer.writeheader()

                        writer.writerow(result)
                        file.flush()

    finally:
        scale_workers(3)

    baseline = statistics.mean(
        row["elapsed_seconds"]
        for row in results
        if row["workers"] == 1
    )

    print("\nSTRESS BENCHMARK SUMMARY")
    print("-" * 75)

    for workers in WORKER_COUNTS:
        rows = [
            row for row in results
            if row["workers"] == workers
        ]

        elapsed = statistics.mean(
            row["elapsed_seconds"] for row in rows
        )

        p95 = statistics.mean(
            row["api_p95_ms"] for row in rows
        )

        speedup = baseline / elapsed

        print(
            f"Workers={workers} | "
            f"Mean={elapsed:.2f}s | "
            f"Throughput={JOB_COUNT / elapsed:.2f}/s | "
            f"Speedup={speedup:.2f}x | "
            f"Efficiency={speedup / workers * 100:.1f}% | "
            f"Mean trial API p95={p95:.2f}ms"
        )

    print(f"\nResults saved to {OUTPUT}")


if __name__ == "__main__":
    main()
