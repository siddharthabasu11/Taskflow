import subprocess
import statistics
import csv
from pathlib import Path

from worker_scaling import scale_workers


OUTPUT = Path(__file__).parent / "stress_results_internal.csv"


def execute(*args):
    return subprocess.check_output(
        ["kubectl", "exec", "-n", "taskflow",
         "benchmark", "--", *args],
        text=True
    )


def main():
    execute("rm", "-f", "/tmp/stress_internal.csv")

    try:
        for workers in [1, 3, 5]:
            scale_workers(workers)

            subprocess.run(
                [
                    "kubectl", "exec",
                    "-n", "taskflow",
                    "benchmark", "--",
                    "python",
                    "/tmp/benchmarks/internal_runner.py",
                    str(workers)
                ],
                check=True
            )

    finally:
        try:
            OUTPUT.write_text(
                execute("cat", "/tmp/stress_internal.csv")
            )
        finally:
            scale_workers(3)

    with OUTPUT.open() as file:
        rows = list(csv.DictReader(file))

    baseline = statistics.mean(
        float(row["elapsed_seconds"])
        for row in rows
        if int(row["workers"]) == 1
    )

    print("\nINTERNAL STRESS BENCHMARK")
    print("-" * 75)

    for workers in [1, 3, 5]:
        trials = [
            row for row in rows
            if int(row["workers"]) == workers
        ]

        elapsed = statistics.mean(
            float(row["elapsed_seconds"])
            for row in trials
        )

        p95 = statistics.mean(
            float(row["api_p95_ms"])
            for row in trials
        )

        speedup = baseline / elapsed

        print(
            f"Workers={workers} | "
            f"Mean={elapsed:.2f}s | "
            f"Throughput={1000 / elapsed:.2f}/s | "
            f"Speedup={speedup:.2f}x | "
            f"Efficiency={speedup / workers * 100:.1f}% | "
            f"API p95={p95:.2f}ms"
        )

    print(f"\nResults saved to {OUTPUT}")


if __name__ == "__main__":
    main()
