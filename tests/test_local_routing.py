import pytest

from gateway.schemas import ChatCompletionRequest
from providers.mock import MockProvider
from providers.registry import PROVIDERS
from routing.engine import routing_engine


def make_request():
    return ChatCompletionRequest(
        model="relay-local",
        messages=[
            {
                "role": "user",
                "content": "Explain Spark",
            }
        ],
    )


@pytest.mark.asyncio
async def test_local_primary(monkeypatch):
    primary = MockProvider("Qwen3", latency=0)

    monkeypatch.setitem(
        PROVIDERS,
        "ollama-qwen3",
        primary,
    )

    result = await routing_engine.route(make_request())

    assert result.provider == "ollama-qwen3"
    assert len(result.attempts) == 1


@pytest.mark.asyncio
async def test_local_fallback(monkeypatch):
    primary = MockProvider("Qwen3", latency=0)
    primary.available = False

    secondary = MockProvider("Gemma3", latency=0)

    monkeypatch.setitem(
        PROVIDERS,
        "ollama-qwen3",
        primary,
    )

    monkeypatch.setitem(
        PROVIDERS,
        "ollama-gemma3",
        secondary,
    )

    result = await routing_engine.route(make_request())

    assert result.provider == "ollama-gemma3"
    assert len(result.attempts) == 2
    assert result.attempts[0]["status"] == "failed"
    assert result.attempts[1]["status"] == "success"
