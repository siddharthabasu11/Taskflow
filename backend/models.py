from datetime import datetime

from sqlalchemy import String, Integer, DateTime, JSON, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import ForeignKey, CheckConstraint
from backend.database import Base
#Every submitted job will have an ID, task type, input parameters, priority, execution status and retry information.
class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    name: Mapped[str] = mapped_column(String(200))

    task_type: Mapped[str] = mapped_column(String(100))

    payload: Mapped[dict] = mapped_column(JSON, default=dict)

    status: Mapped[str] = mapped_column(
        String(20), default="pending", index=True
    )

    priority: Mapped[int] = mapped_column(Integer, default=0)

    retries: Mapped[int] = mapped_column(Integer, default=0)

    max_retries: Mapped[int] = mapped_column(Integer, default=3)

    result: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    worker_id: Mapped[str | None] = mapped_column(
    String(200), nullable=True
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(
    DateTime(timezone=True), nullable=True
    )
    lease_version: Mapped[int] = mapped_column(
    Integer, default=0, server_default="0"
    )

    workflow_id: Mapped[int | None] = mapped_column(
    ForeignKey("workflows.id"),
    nullable=True,
    index=True
    )
    owner_id: Mapped[int | None] = mapped_column(
    ForeignKey("users.id"),
    nullable=True,
    index=True
    )   

class JobDependency(Base):
    __tablename__ = "job_dependencies"

    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=True
    )

    depends_on_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=True
    )

    __table_args__ = (
        CheckConstraint("job_id != depends_on_id"),
    )

class Workflow(Base):
    __tablename__ = "workflows"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    owner_id: Mapped[int | None] = mapped_column(
    ForeignKey("users.id"),
    nullable=True,
    index=True
)

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    username: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )