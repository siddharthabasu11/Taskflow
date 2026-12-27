import os
import socket
import time

from sqlalchemy import update, func, text
from sqlalchemy.exc import SQLAlchemyError
from redis.exceptions import RedisError

from backend.database import SessionLocal
from backend.models import Job
from backend.task_queue import dequeue_job, enqueue_job
from backend.tasks import execute_task


WORKER_ID = f"{socket.gethostname()}-{os.getpid()}"
LEASE_SECONDS = 90


def process_job(job_id: int):
    # Claim the job
    with SessionLocal() as db:
        statement = (
            update(Job)
            .where(
                Job.id == job_id,
                Job.status == "pending"
            )
            .values(
                status="running",
                worker_id=WORKER_ID,
                lease_expires_at=(
                    func.now()
                    + text(f"INTERVAL '{LEASE_SECONDS} seconds'")
                ),
                lease_version=Job.lease_version + 1
            )
            .returning(Job)
        )

        job = db.scalars(statement).first()

        if job is None:
            db.rollback()
            return

        db.commit()

    print(f"[{WORKER_ID}] Executing job {job_id}", flush=True)

    # Execute the task
    try:
        result = execute_task(job.task_type, job.payload)

        values = {
            "status": "completed",
            "result": result
        }

    except Exception as exc:
        if job.retries < job.max_retries:
            values = {
                "status": "pending",
                "retries": job.retries + 1
            }
        else:
            values = {
                "status": "failed",
                "result": {"error": str(exc)}
            }

    values["worker_id"] = None
    values["lease_expires_at"] = None

    # Save the result only if ownership is still valid
    with SessionLocal() as db:
        statement = (
            update(Job)
            .where(
                Job.id == job_id,
                Job.status == "running",
                Job.worker_id == WORKER_ID,
                Job.lease_version == job.lease_version,
                Job.lease_expires_at > func.now()
            )
            .values(**values)
            .returning(Job.id)
        )

        updated_id = db.scalar(statement)
        db.commit()

    if updated_id is None:
        print(f"Stale execution rejected: {job_id}", flush=True)
        return

    if values["status"] == "pending":
        enqueue_job(job_id, job.priority)

    print(f"Job {job_id}: {values['status']}", flush=True)


def run_worker():
    print(f"Worker {WORKER_ID} started", flush=True)

    while True:
        try:
            job_id = dequeue_job()

            if job_id is not None:
                process_job(job_id)

        except (RedisError, SQLAlchemyError) as exc:
            print(f"Infrastructure error: {exc}", flush=True)
            time.sleep(2)


if __name__ == "__main__":
    run_worker()