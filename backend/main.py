from collections import Counter

from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Job, JobDependency, Workflow, User
from backend.schemas import JobCreate, JobResponse, WorkflowCreate
from backend.task_queue import enqueue_job
from backend.scheduler import topological_sort
from backend.auth_routes import router as auth_router
from backend.auth import get_current_user



app = FastAPI(
    title="TaskFlow",
    description="Distributed Task Scheduling Platform",
    version="0.1.0",
)

app.include_router(auth_router)


@app.get("/")
def root():
    return {"message": "TaskFlow API"}


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "status": "healthy",
        "database": "connected"
    }


# Job endpoints

@app.post("/jobs", response_model=JobResponse, status_code=201)
def create_job(
    job: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    new_job = Job(
        **job.model_dump(),
        owner_id=current_user.id
    )

    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    enqueue_job(new_job.id, new_job.priority)

    return new_job


@app.get("/jobs", response_model=list[JobResponse])
def list_jobs(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    statement = (
        select(Job)
        .where(Job.owner_id == current_user.id)
        .order_by(Job.id.desc())
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@app.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    job = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.owner_id == current_user.id
        )
    )

    if job is None:
        raise HTTPException(404, "Job not found")

    return job


# Workflow endpoints

@app.post("/workflows", status_code=201)
def create_workflow(
    workflow: WorkflowCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    graph = {
        job.key: job.dependencies
        for job in workflow.jobs
    }

    if not graph:
        raise HTTPException(400, "Workflow cannot be empty")

    if len(graph) != len(workflow.jobs):
        raise HTTPException(400, "Duplicate job keys")

    for dependencies in graph.values():
        if len(dependencies) != len(set(dependencies)):
            raise HTTPException(400, "Duplicate dependencies")

    try:
        order = topological_sort(graph)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    new_workflow = Workflow(
        name=workflow.name,
        owner_id=current_user.id
    )

    db.add(new_workflow)
    db.flush()

    workflow_id = new_workflow.id

    job_ids = {}
    ready_jobs = []

    for job in workflow.jobs:
        new_job = Job(
            **job.model_dump(exclude={"key", "dependencies"}),
            workflow_id=workflow_id,
            owner_id=current_user.id,
            status="blocked" if job.dependencies else "pending"
        )

        db.add(new_job)
        db.flush()

        job_ids[job.key] = new_job.id

        if not job.dependencies:
            ready_jobs.append(
                (new_job.id, new_job.priority)
            )

    for job in workflow.jobs:
        for dependency in job.dependencies:
            db.add(
                JobDependency(
                    job_id=job_ids[job.key],
                    depends_on_id=job_ids[dependency]
                )
            )

    db.commit()

    for job_id, priority in ready_jobs:
        enqueue_job(job_id, priority)

    return {
        "id": workflow_id,
        "name": workflow.name,
        "jobs": job_ids,
        "topological_order": order
    }


def calculate_workflow_status(jobs):
    counts = Counter(job.status for job in jobs)

    total = len(jobs)
    completed = counts["completed"]
    failed = counts["failed"]

    if total == 0:
        status = "pending"
    elif completed == total:
        status = "completed"
    elif completed + failed == total:
        status = "failed"
    elif counts["running"] or completed or failed:
        status = "running"
    else:
        status = "pending"

    return {
        "status": status,
        "total_jobs": total,
        "completed_jobs": completed,
        "failed_jobs": failed,
        "progress": round(completed / total * 100, 2)
        if total else 0
    }


@app.get("/workflows")
def list_workflows(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    workflows = db.scalars(
        select(Workflow)
        .where(Workflow.owner_id == current_user.id)
        .order_by(Workflow.id.desc())
    ).all()

    result = []

    for workflow in workflows:
        jobs = db.scalars(
            select(Job).where(
                Job.workflow_id == workflow.id,
                Job.owner_id == current_user.id
            )
        ).all()

        result.append({
            "id": workflow.id,
            "name": workflow.name,
            **calculate_workflow_status(jobs)
        })

    return result


@app.get("/workflows/{workflow_id}")
def get_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    workflow = db.scalar(
        select(Workflow).where(
            Workflow.id == workflow_id,
            Workflow.owner_id == current_user.id
        )
    )

    if workflow is None:
        raise HTTPException(404, "Workflow not found")

    jobs = db.scalars(
        select(Job)
        .where(
            Job.workflow_id == workflow_id,
            Job.owner_id == current_user.id
        )
        .order_by(Job.id)
    ).all()

    job_ids = [job.id for job in jobs]

    dependencies = db.scalars(
        select(JobDependency).where(
            JobDependency.job_id.in_(job_ids),
            JobDependency.depends_on_id.in_(job_ids)
        )
    ).all()

    return {
        "id": workflow.id,
        "name": workflow.name,
        **calculate_workflow_status(jobs),
        "jobs": [
            JobResponse.model_validate(
                job, from_attributes=True
            ).model_dump()
            for job in jobs
        ],
        "dependencies": [
            {
                "job_id": dep.job_id,
                "depends_on_id": dep.depends_on_id
            }
            for dep in dependencies
        ]
    }