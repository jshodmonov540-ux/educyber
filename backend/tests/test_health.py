from fastapi.testclient import TestClient


def test_healthz_endpoint(client: TestClient):
    response = client.get("/healthz")
    # In development without running postgres/redis, returns 503 Service Unavailable with degraded status
    assert response.status_code in (200, 503)
    data = response.json()
    assert "status" in data
    assert "database" in data
    assert "redis" in data


def test_api_v1_health_endpoint(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code in (200, 503)
    data = response.json()
    assert "status" in data
    assert "dependencies" in data
    assert "version" in data
    assert data["version"] == "1.0.0"
    assert "database" in data["dependencies"]
    assert "redis" in data["dependencies"]
