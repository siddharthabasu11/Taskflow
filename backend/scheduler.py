from collections import deque
from sqlalchemy import select, update
from sqlalchemy.orm import aliased

from backend.database import SessionLocal
from backend.models import Job, JobDependency

def topological_sort(graph: dict[str, list[str]]) -> list[str]:    
    indegree = {node: 0 for node in graph}
    adjacency = {node: [] for node in graph}
    for node, dependencies in graph.items():
        for dependency in dependencies:
            if dependency not in graph:
                raise ValueError(f"Unknown dependency: {dependency}")

            adjacency[dependency].append(node)
            indegree[node] += 1

    queue = deque(
        node for node in graph if indegree[node] == 0
    )

    order = []

    while queue:
        node = queue.popleft()
        order.append(node)

        for neighbor in adjacency[node]:
            indegree[neighbor] -= 1

            if indegree[neighbor] == 0:
                queue.append(neighbor)

    if len(order) != len(graph):
        raise ValueError("Circular dependency detected")

    return order

def resolve_dependencies():
    parent = aliased(Job)

    unfinished_dependencies = (
        select(JobDependency.job_id)
        .join(parent, parent.id == JobDependency.depends_on_id)
        .where(
            JobDependency.job_id == Job.id,
            parent.status != "completed"
        )
        .exists()
    )

    failed_dependencies = (
        select(JobDependency.job_id)
        .join(parent, parent.id == JobDependency.depends_on_id)
        .where(
            JobDependency.job_id == Job.id,
            parent.status == "failed"
        )
        .exists()
    )

    with SessionLocal() as db:
        failed = db.execute(
            update(Job)
            .where(
                Job.status == "blocked",
                failed_dependencies
            )
            .values(
                status="failed",
                result={"error": "Prerequisite job failed"}
            )
            .returning(Job.id)
        ).scalars().all()

        ready = db.execute(
            update(Job)
            .where(
                Job.status == "blocked",
                ~unfinished_dependencies
            )
            .values(status="pending")
            .returning(Job.id)
        ).scalars().all()

        db.commit()

    for job_id in failed:
        print(f"Dependency failure: job {job_id}", flush=True)

    for job_id in ready:
        print(f"Unblocked job {job_id}", flush=True)