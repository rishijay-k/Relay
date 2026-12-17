import pytest

from gateway.schemas import ChatCompletionRequest
from providers.errors import (
    PermanentProviderError,
    TransientProviderError,
)
from providers.registry import PROVIDERS
from routing.circuit_breaker import CircuitState
from routing.circuits import CIRCUITS
from routing.engine import routing_engine
from routing.exceptions import AllProvidersUnavailableError


def make_request(model="mock-openai"):
    return ChatCompletionRequest(
        model=model,
        messages=[
            {
                "role": "user",
                "content": "Explain Apache Spark",
            }
        ],
    )


@pytest.mark.asyncio
async def test_routing_retry_recovers(monkeypatch):
    provider = PROVIDERS["mock-openai"]
    original = provider.complete
    calls = 0

    async def temporary_failure(request):
        nonlocal calls
        calls += 1

        if calls < 2:
            raise TransientProviderError(
                "Connection unavailable"
            )

        return await original(request)

    monkeypatch.setattr(
        provider,
        "complete",
        temporary_failure,
    )

    result = await routing_engine.route(make_request())

    assert result.provider == "mock-openai"
    assert calls == 2
    assert CIRCUITS["mock-openai"].failure_count == 0


@pytest.mark.asyncio
async def test_retry_exhaustion_triggers_fallback(monkeypatch):
    calls = 0

    async def unavailable(request):
        nonlocal calls
        calls += 1
        raise TransientProviderError("Unavailable")

    monkeypatch.setattr(
        PROVIDERS["mock-openai"],
        "complete",
        unavailable,
    )

    result = await routing_engine.route(
        make_request("relay-auto")
    )

    assert calls == 3
    assert result.provider == "mock-anthropic"
    assert result.attempts[0]["status"] == "failed"


@pytest.mark.asyncio
async def test_permanent_error_not_retried(monkeypatch):
    calls = 0

    async def invalid(request):
        nonlocal calls
        calls += 1
        raise PermanentProviderError("Invalid request")

    monkeypatch.setattr(
        PROVIDERS["mock-openai"],
        "complete",
        invalid,
    )

    with pytest.raises(AllProvidersUnavailableError):
        await routing_engine.route(make_request())

    assert calls == 1


@pytest.mark.asyncio
async def test_half_open_allows_one_attempt(monkeypatch):
    circuit = CIRCUITS["mock-openai"]

    for _ in range(3):
        generation = circuit.acquire()
        circuit.record_failure(generation)

    circuit.opened_at -= circuit.recovery_timeout + 1

    calls = 0

    async def failed_probe(request):
        nonlocal calls
        calls += 1
        raise TransientProviderError("Still unavailable")

    monkeypatch.setattr(
        PROVIDERS["mock-openai"],
        "complete",
        failed_probe,
    )

    with pytest.raises(AllProvidersUnavailableError):
        await routing_engine.route(make_request())

    assert calls == 1
    assert circuit.state == CircuitState.OPEN
