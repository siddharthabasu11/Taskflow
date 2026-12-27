# TaskMesh

A distributed workflow orchestration engine supporting dependency-aware scheduling, concurrent task execution, priority queues, and automatic failure recovery.

**Tech Stack:** Python · FastAPI · PostgreSQL · Redis · React · Docker · Kubernetes · AWS EC2 · GitHub Actions

## Features

- **Distributed execution:** Independently scalable workers and Redis-backed priority queues.
- **Workflow orchestration:** DAG scheduling using Kahn's algorithm, dependency resolution, and failure propagation.
- **Fault tolerance:** Atomic job claiming, versioned leases, automatic retries, and crash recovery.
- **Authentication:** JWT authentication, password hashing, and user-level resource isolation.
- **Infrastructure:** Docker Compose, Kubernetes orchestration, AWS EC2 deployment, and automated CI.

## Architecture

```mermaid
flowchart TD
    UI[React / Nginx] --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    API --> Redis[(Redis Priority Queue)]
    Redis --> Workers[Distributed Workers]
    Workers --> DB
    Scheduler[Recovery and DAG Scheduler] --> DB
    Scheduler --> Redis
```

PostgreSQL maintains authoritative job state, Redis distributes tasks, and the recovery service reconciles pending jobs and reclaims expired worker leases.

## Performance

Benchmarked using 9,000 synthetic tasks with 20 concurrent API requests on a local Kubernetes cluster.

| Workers | Completion Time | Throughput | Speedup |
|---|---:|---:|---:|
| 1 | 15.02 s | 66.58 jobs/s | 1.00× |
| 3 | 4.80 s | 208.39 jobs/s | 3.13× |
| 5 | 3.01 s | 332.37 jobs/s | 4.99× |

- 99.8% scaling efficiency across five worker replicas.
- 80% reduction in batch completion time.
- 33.06 ms mean trial p95 API latency with five workers.
- Successful task recovery following forced worker termination.

Benchmark scripts and results are available in `benchmarks/`.

## Quickstart

```bash
git clone https://github.com/siddharthabasu11/TaskMesh.git
cd TaskMesh

umask 077
printf 'POSTGRES_PASSWORD=%s\nJWT_SECRET=%s\n' \
  "$(openssl rand -hex 24)" \
  "$(openssl rand -hex 32)" > .env

docker compose up -d --build --scale worker=2
```

- Dashboard: http://localhost:8080
- API documentation: http://localhost:8001/docs

## Deployment

- **Docker Compose:** Local development and containerized deployment.
- **Kubernetes:** Replicated API, frontend, and worker services with persistent storage and health checks. Manifests are available in `k8s/`.
- **AWS EC2:** Successfully deployed and validated on an Ubuntu t3.small instance.
- **GitHub Actions:** Automated backend tests, migration validation, frontend builds, and Docker image builds.

## Limitations

The system provides at-least-once task execution with fixed-duration leases. Benchmarks use synthetic workloads on single-node Kubernetes; AWS deployment validates functionality rather than production-scale performance.