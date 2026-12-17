import pytest
from fastapi.testclient import TestClient

from gateway.main import app
from providers.registry import PROVIDERS

client = TestClient(app)


def payload(model="mock-openai"):
    return {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": "Explain data engineering",
            }
        ],
    }


@pytest.mark.parametrize(
    "model",
    ["mock-openai", "mock-anthropic", "mock-local"],
)
def test_chat_completion(model):
    response = client.post(
        "/v1/chat/completions",
        json=payload(model),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["model"] == model
    assert data["object"] == "chat.completion"
    assert data["usage"]["total_tokens"] > 0
    assert data["choices"][0]["message"]["role"] == "assistant"


def test_unknown_model():
    response = client.post(
        "/v1/chat/completions",
        json=payload("unknown-model"),
    )

    assert response.status_code == 404


def test_empty_messages():
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "mock-openai",
            "messages": [],
        },
    )

    assert response.status_code == 422


def test_provider_failure():
    provider = PROVIDERS["mock-openai"]
    provider.available = False

    try:
        response = client.post(
            "/v1/chat/completions",
            json=payload(),
        )

        assert response.status_code == 503

    finally:
        provider.available = True


def test_unsupported_streaming():
    request = payload()
    request["stream"] = True

    response = client.post(
        "/v1/chat/completions",
        json=request,
    )

    assert response.status_code == 422
