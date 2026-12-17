import pytest
from fastapi.testclient import TestClient

from gateway.main import app
from providers.registry import PROVIDERS

client = TestClient(app)


@pytest.fixture(autouse=True)
def restore_providers():
    original = {
        name: (provider.available, provider.latency)
        for name, provider in PROVIDERS.items()
        if name.startswith("mock-")
    }

    yield

    for name, state in original.items():
        PROVIDERS[name].available = state[0]
        PROVIDERS[name].latency = state[1]


def request_payload(model="relay-auto"):
    return {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": "Explain predictive analytics",
            }
        ],
    }


def test_primary_provider_success():
    response = client.post(
        "/v1/chat/completions",
        json=request_payload(),
    )

    assert response.status_code == 200
    assert response.headers["X-Relay-Provider"] == "mock-openai"
    assert response.headers["X-Relay-Attempts"] == "1"
    assert response.headers["X-Relay-Fallback"] == "false"


def test_secondary_provider_fallback():
    PROVIDERS["mock-openai"].available = False

    response = client.post(
        "/v1/chat/completions",
        json=request_payload(),
    )

    assert response.status_code == 200
    assert response.headers["X-Relay-Provider"] == "mock-anthropic"
    assert response.headers["X-Relay-Attempts"] == "2"
    assert response.headers["X-Relay-Fallback"] == "true"


def test_tertiary_provider_fallback():
    PROVIDERS["mock-openai"].available = False
    PROVIDERS["mock-anthropic"].available = False

    response = client.post(
        "/v1/chat/completions",
        json=request_payload(),
    )

    assert response.status_code == 200
    assert response.headers["X-Relay-Provider"] == "mock-local"
    assert response.headers["X-Relay-Attempts"] == "3"
    assert response.headers["X-Relay-Fallback"] == "true"


def test_all_providers_unavailable():
    for name, provider in PROVIDERS.items():
        if not name.startswith("mock-"):
            continue
        provider.available = False

    response = client.post(
        "/v1/chat/completions",
        json=request_payload(),
    )

    assert response.status_code == 503


def test_timeout_fallback(monkeypatch):
    from routing import engine

    monkeypatch.setattr(
        engine,
        "PROVIDER_TIMEOUT_SECONDS",
        0.2,
    )

    PROVIDERS["mock-openai"].latency = 0.5

    response = client.post(
        "/v1/chat/completions",
        json=request_payload(),
    )

    assert response.status_code == 200
    assert response.headers["X-Relay-Provider"] == "mock-anthropic"
    assert response.headers["X-Relay-Attempts"] == "2"


def test_explicit_model_does_not_fallback():
    PROVIDERS["mock-openai"].available = False

    response = client.post(
        "/v1/chat/completions",
        json=request_payload("mock-openai"),
    )

    assert response.status_code == 503


def test_total_routing_deadline(monkeypatch):
    from routing import engine

    monkeypatch.setattr(
        engine,
        "TOTAL_ROUTING_TIMEOUT_SECONDS",
        0.1,
    )

    for name, provider in PROVIDERS.items():
        if not name.startswith("mock-"):
            continue
        provider.latency = 1.0

    response = client.post(
        "/v1/chat/completions",
        json=request_payload(),
    )

    assert response.status_code == 503
