import time

from sqlalchemy import select, update, func, or_, case
from sqlalchemy.exc import SQLAlchemyError
from redis.exceptions import RedisError

from backend.database import SessionLocal
from backend.models import Job
from backend.task_queue import enqueue_job
from backend.scheduler import resolve_dependencies

RECOVERY_INTERVAL = 5


def recover_jobs():
    with SessionLocal() as db:

        # Find jobs whose leases have expired
        statement = (
            update(Job)
            .where(
                Job.status == "running",
                or_(
                    Job.lease_expires_at.is_(None),
                    Job.lease_expires_at <= func.now()
                )
            )
            .values(
                status=case(
                    (Job.retries < Job.max_retries, "pending"),
                    else_="failed"
                ),
                retries=case(
                    (Job.retries < Job.max_retries, Job.retries + 1),
                    else_=Job.retries
                ),
                worker_id=None,
                lease_expires_at=None,
                lease_version=Job.lease_version + 1
            )
            .returning(Job.id, Job.status)
        )

        recovered = db.execute(statement).all()
        db.commit()

        for job_id, status in recovered:
            print(f"Recovered job {job_id}: {status}", flush=True)

        # Find all pending jobs
        pending = db.execute(
            select(Job.id, Job.priority)
            .where(Job.status == "pending")
        ).all()

    # Restore pending jobs to Redis
    for job_id, priority in pending:
        enqueue_job(job_id, priority)


def run_recovery():
    print("Recovery service started", flush=True)

    while True:
        try:
            resolve_dependencies()
            recover_jobs()

        except (RedisError, SQLAlchemyError) as exc:
            print(f"Recovery error: {exc}", flush=True)

        time.sleep(RECOVERY_INTERVAL)


if __name__ == "__main__":
    run_recovery()