import csv
import os
import sys

import httpx
import psycopg2

import stress_test


stress_test.BASE_URL = "http://api:8001"


def query_database(sql):
    url = os.environ["DATABASE_URL"].replace(
        "postgresql+psycopg2://",
        "postgresql://",
        1
    )

    connection = psycopg2.connect(url)

    try:
        with connection.cursor() as cursor:
            cursor.execute(sql)
            row = cursor.fetchone()
            return "|".join(str(value) for value in row)
    finally:
        connection.close()


stress_test.query_database = query_database


def main():
    workers = int(sys.argv[1])

    with httpx.Client(
        base_url=stress_test.BASE_URL,
        timeout=30,
        limits=httpx.Limits(
            max_connections=stress_test.CONCURRENCY,
            max_keepalive_connections=stress_test.CONCURRENCY
        )
    ) as client:

        stress_test.authenticate(client)

        for trial in range(1, stress_test.TRIALS + 1):
            result = stress_test.run_trial(
                client, workers, trial
            )

            with open(
                "/tmp/stress_internal.csv",
                "a",
                newline=""
            ) as file:

                writer = csv.DictWriter(
                    file,
                    fieldnames=list(result)
                )

                if file.tell() == 0:
                    writer.writeheader()

                writer.writerow(result)


if __name__ == "__main__":
    main()
