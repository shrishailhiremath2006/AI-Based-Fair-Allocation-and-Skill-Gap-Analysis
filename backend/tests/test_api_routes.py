"""API integration tests hitting the backend /api routes."""

import pytest


def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello World"}


def test_skills_catalog_endpoint(client):
    response = client.get("/skills")
    assert response.status_code == 200
    data = response.json()
    assert "categories" in data
    assert "language" in data["categories"]
    assert "framework" in data["categories"]


def test_resume_parse_endpoint(client):
    payload = {"resume_text": "Experienced in Python, FastAPI, Docker, and React."}
    response = client.post("/resume/parse", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "skills" in data
    keys = [s["key"] for s in data["skills"]]
    assert "python" in keys
    assert "fastapi" in keys
    assert "docker" in keys
    assert "react" in keys


def test_auth_demo_login(client):
    payload = {"email": "demo@skillgap.ai", "password": "demo1234"}
    response = client.post("/auth/login", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "demo@skillgap.ai"
    assert "skills" in data
    assert "skillgap_session" in response.cookies


def test_auth_me_requires_cookie(client):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_allocations_sample_and_run(client):
    sample_resp = client.get("/allocations/sample")
    assert sample_resp.status_code == 200
    sample = sample_resp.json()
    assert len(sample["candidates"]) >= 4
    assert len(sample["roles"]) >= 3

    login = client.post("/auth/login", json={"email": "demo@skillgap.ai", "password": "demo1234"})
    assert login.status_code == 200

    run_resp = client.post("/allocations/run", json=sample, cookies=login.cookies)
    assert run_resp.status_code == 200
    data = run_resp.json()
    assert len(data["assignments"]) == 4
    assert data["fairness_metrics"]["parity_status"] == "FAIR_PARITY"

    history_resp = client.get("/allocations", cookies=login.cookies)
    assert history_resp.status_code == 200
    assert len(history_resp.json()) >= 1
