from uuid import uuid4


def create_user(client):
    username = f"user_{uuid4().hex}"
    password = "testpassword123"

    response = client.post(
        "/auth/register",
        json={"username": username, "password": password}
    )
    assert response.status_code == 201

    response = client.post(
        "/auth/login",
        data={"username": username, "password": password}
    )
    assert response.status_code == 200

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    assert client.get("/health").status_code == 200


def test_registration_and_login(client):
    headers = create_user(client)

    response = client.get("/auth/me", headers=headers)

    assert response.status_code == 200
    assert "username" in response.json()
    assert "password_hash" not in response.json()


def test_unauthorized_access(client):
    assert client.get("/jobs").status_code == 401
    assert client.get("/workflows").status_code == 401


def test_job_isolation(client):
    owner = create_user(client)
    stranger = create_user(client)

    response = client.post(
        "/jobs",
        headers=owner,
        json={
            "name": "Private job",
            "task_type": "sum",
            "payload": {"numbers": [1, 2, 3]}
        }
    )

    assert response.status_code == 201

    job_id = response.json()["id"]

    assert client.get(
        f"/jobs/{job_id}", headers=owner
    ).status_code == 200

    assert client.get(
        f"/jobs/{job_id}", headers=stranger
    ).status_code == 404

    assert client.get(
        "/jobs", headers=stranger
    ).json() == []


def test_workflow_isolation(client):
    owner = create_user(client)
    stranger = create_user(client)

    response = client.post(
        "/workflows",
        headers=owner,
        json={
            "name": "Private workflow",
            "jobs": [
                {
                    "key": "A",
                    "name": "Task A",
                    "task_type": "sum",
                    "payload": {"numbers": [1, 2]},
                    "dependencies": []
                },
                {
                    "key": "B",
                    "name": "Task B",
                    "task_type": "sum",
                    "payload": {"numbers": [3, 4]},
                    "dependencies": ["A"]
                }
            ]
        }
    )

    assert response.status_code == 201

    workflow_id = response.json()["id"]

    response = client.get(
        f"/workflows/{workflow_id}", headers=owner
    )

    assert response.status_code == 200
    assert response.json()["total_jobs"] == 2
    assert len(response.json()["dependencies"]) == 1

    assert client.get(
        f"/workflows/{workflow_id}", headers=stranger
    ).status_code == 404

    assert client.get(
        "/workflows", headers=stranger
    ).json() == []
