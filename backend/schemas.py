from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

class JobCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    task_type: str = Field(min_length=1, max_length=100)
    payload: dict = Field(default_factory=dict)
    priority: int = Field(default=0, ge=0, le=100)
    max_retries: int = Field(default=3, ge=0, le=10)


class JobResponse(JobCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    retries: int
    result: dict | None
    created_at: datetime

class WorkflowJobCreate(JobCreate):
    key: str
    dependencies: list[str] = Field(default_factory=list)


class WorkflowCreate(BaseModel):
    name: str
    jobs: list[WorkflowJobCreate]

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    id: int
    username: str

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"