import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import engine, get_db
from backend.main import app


@pytest.fixture
def client(monkeypatch):
    test_engine = create_engine(
        engine.url.set(database="taskflow_api_test")
    )

    TestSession = sessionmaker(bind=test_engine)

    def override_get_db():
        with TestSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    monkeypatch.setattr(
        "backend.main.enqueue_job",
        lambda job_id, priority: None
    )

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        test_engine.dispose()
