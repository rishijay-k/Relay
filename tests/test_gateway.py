from fastapi.testclient import TestClient

from gateway.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["project"] == "Relay"


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["service"] == "relay-gateway"


def test_unknown_endpoint():
    response = client.get("/unknown")

    assert response.status_code == 404
