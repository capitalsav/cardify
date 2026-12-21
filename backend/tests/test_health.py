"""Tests for GET /health. Also the first check that the `client` fixture works."""

from fastapi.testclient import TestClient


def test_health_reports_ok(client: TestClient):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
