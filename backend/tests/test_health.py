from fastapi.testclient import TestClient

from app.main import app


def test_health():
    assert TestClient(app).get("/api/health").json() == {"status": "ok"}


def test_screens_are_stubbed():
    assert TestClient(app).get("/api/coverage").status_code == 501
