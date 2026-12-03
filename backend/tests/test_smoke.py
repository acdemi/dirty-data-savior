from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import app


def test_main_app_imports() -> None:
    assert isinstance(app, FastAPI)
    assert app.title == "Dirty Data Savior API"


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "dirty-data-savior-backend",
    }
