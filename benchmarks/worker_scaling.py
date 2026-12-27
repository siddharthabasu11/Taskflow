import json
import csv
import secrets
import statistics
import subprocess
import time
from pathlib import Path

import httpx


BASE_URL = "http://localhost:8002"
NAMESPACE = "taskflow"
WORKER_COUNTS = [1, 3, 5]
JOBS_PER_TRIAL = 30
TRIALS = 3
SLEEP_SECONDS = 2

OUTPUT = Path(__file__).resolve().parent / "results.csv"


def scale_workers(count):
    subprocess.run(
        [
            "kubectl", "scale", "deployment/worker",
            f"--replicas={count}", "-n", NAMESPACE
        ],
        check=True
    )

    deadline = time.monotonic() + 180

    while time.monotonic() < deadline:
        output = subprocess.check_output(
            [
                "kubectl", "get", "pods",
                "-n", NAMESPACE,
                "-l", "app=worker",
                "-o", "json"
            ],
            text=True
        )

        pods = json.loads(output)["items"]

        ready = [
            pod for pod in pods
            if not pod["metadata"].get("deletionTimestamp")
            and pod["status"].get("phase") == "Running"
            and any(
                condition["type"] == "Ready"
                and condition["status"] == "True"
                for condition in pod["status"].get("conditions", [])
            )
        ]

        print(
            f"Waiting for workers: "
            f"total={len(pods)}, ready={len(ready)}, "
            f"target={count}",
            flush=True
        )

        if len(pods) == count and len(ready) == count:
            print(f"Verified exactly {count} ready workers")
            return

        time.sleep(2)

    raise TimeoutError("Worker scaling did not stabilize")


def authenticate(client):
    response = client.get("/openapi.json")
    response.raise_for_status()
    paths = response.json()["paths"]

    register_path = next(
        path for path in paths
        if path.endswith("/register") and "post" in paths[path]
    )

    login_path = next(
        path for path in paths
        if path.endswith("/login") and "post" in paths[path]
    )

    credentials = {
        "username": f"benchmark_{secrets.token_hex(5)}",
        "password": secrets.token_urlsafe(24)
    }

    response = client.post(register_path, json=credentials)
    response.raise_for_status()

    content = paths[login_path]["post"].get(
        "requestBody", {}
    ).get("content", {})

    if "application/x-www-form-urlencoded" in content:
        response = client.post(login_path, data=credentials)
    else:
        response = client.post(login_path, json=credentials)

    response.raise_for_status()

    client.headers["Authorization"] = (
        f"Bearer {response.json()['access_token']}"
    )


def run_trial(client, workers, trial):
    job_ids = set()
    start = time.perf_counter()

    for i in range(JOBS_PER_TRIAL):
        response = client.post(
            "/jobs",
            json={
                "name": f"benchmark-w{workers}-t{trial}-j{i}",
                "task_type": "sleep",
                "payload": {"seconds": SLEEP_SECONDS},
                "priority": 0,
                "max_retries": 0
            }
        )
        response.raise_for_status()
        job_ids.add(response.json()["id"])

    submission_time = time.perf_counter() - start

    while True:
        response = client.get("/jobs", params={"limit": 100})
        response.raise_for_status()

        jobs = [
            job for job in response.json()
            if job["id"] in job_ids
        ]

        if any(job["status"] == "failed" for job in jobs):
            raise RuntimeError("A benchmark job failed")

        completed = sum(
            job["status"] == "completed" for job in jobs
        )

        if completed == JOBS_PER_TRIAL:
            if any(
                job["result"] != {"duration": SLEEP_SECONDS}
                or job["retries"] != 0
                for job in jobs
            ):
                raise RuntimeError("Unexpected benchmark result")
            break

        if time.perf_counter() - start > 180:
            raise TimeoutError("Benchmark trial timed out")

        time.sleep(0.2)

    elapsed = time.perf_counter() - start
    throughput = JOBS_PER_TRIAL / elapsed

    print(
        f"Workers={workers} | Trial={trial} | "
        f"Time={elapsed:.2f}s | "
        f"Throughput={throughput:.3f} jobs/s",
        flush=True
    )

    return {
        "workers": workers,
        "trial": trial,
        "jobs": JOBS_PER_TRIAL,
        "submission_seconds": round(submission_time, 4),
        "elapsed_seconds": round(elapsed, 4),
        "throughput": round(throughput, 4)
    }


def main():
    results = []

    try:
        with httpx.Client(
            base_url=BASE_URL, timeout=15
        ) as client:

            authenticate(client)

            with OUTPUT.open("w", newline="") as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=[
                        "workers", "trial", "jobs",
                        "submission_seconds",
                        "elapsed_seconds", "throughput"
                    ]
                )
                writer.writeheader()

                for workers in WORKER_COUNTS:
                    scale_workers(workers)

                    for trial in range(1, TRIALS + 1):
                        result = run_trial(client, workers, trial)
                        results.append(result)
                        writer.writerow(result)
                        file.flush()

    finally:
        scale_workers(3)

    baseline = statistics.mean(
        row["elapsed_seconds"]
        for row in results
        if row["workers"] == 1
    )

    print("\nBENCHMARK SUMMARY")
    print("-" * 65)

    for workers in WORKER_COUNTS:
        times = [
            row["elapsed_seconds"]
            for row in results
            if row["workers"] == workers
        ]

        mean_time = statistics.mean(times)
        speedup = baseline / mean_time
        efficiency = speedup / workers * 100

        print(
            f"Workers={workers} | "
            f"Mean={mean_time:.2f}s | "
            f"Std={statistics.stdev(times):.2f}s | "
            f"Throughput={JOBS_PER_TRIAL / mean_time:.3f}/s | "
            f"Speedup={speedup:.2f}x | "
            f"Efficiency={efficiency:.1f}%"
        )

    print(f"\nResults saved to {OUTPUT}")


if __name__ == "__main__":
    main()
