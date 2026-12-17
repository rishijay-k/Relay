import pytest
from fastapi.testclient import TestClient

from gateway.main import app
from providers.registry import PROVIDERS
from routing.circuit_breaker import (
    CircuitBreaker,
    CircuitState,
)
from routing.circuits import CIRCUITS

client = TestClient(app)


def fail(circuit):
    generation = circuit.acquire()
    assert generation is not None
    circuit.record_failure(generation)


def open_circuit(circuit):
    for _ in range(3):
        fail(circuit)


def test_initial_state():
    circuit = CircuitBreaker()

    assert circuit.state == CircuitState.CLOSED
    assert circuit.acquire() is not None


def test_open_after_threshold():
    circuit = CircuitBreaker()

    open_circuit(circuit)

    assert circuit.state == CircuitState.OPEN
    assert circuit.acquire() is None


def test_success_resets_failure_count():
    circuit = CircuitBreaker()

    fail(circuit)

    generation = circuit.acquire()
    circuit.record_success(generation)

    assert circuit.failure_count == 0
    assert circuit.state == CircuitState.CLOSED


def test_half_open_recovery():
    circuit = CircuitBreaker(recovery_timeout=0)

    open_circuit(circuit)

    generation = circuit.acquire()

    assert generation is not None
    assert circuit.state == CircuitState.HALF_OPEN

    circuit.record_success(generation)

    assert circuit.state == CircuitState.CLOSED


def test_failed_recovery_reopens_circuit():
    circuit = CircuitBreaker(recovery_timeout=0)

    open_circuit(circuit)

    generation = circuit.acquire()
    circuit.record_failure(generation)

    assert circuit.state == CircuitState.OPEN


def test_single_recovery_probe():
    circuit = CircuitBreaker(recovery_timeout=0)

    open_circuit(circuit)

    assert circuit.acquire() is not None
    assert circuit.acquire() is None


def test_stale_success_cannot_close_circuit():
    circuit = CircuitBreaker()

    generation = circuit.acquire()

    open_circuit(circuit)

    circuit.record_success(generation)

    assert circuit.state == CircuitState.OPEN


def test_probe_release():
    circuit = CircuitBreaker(recovery_timeout=0)

    open_circuit(circuit)

    generation = circuit.acquire()
    circuit.release(generation)

    assert circuit.acquire() is not None


@pytest.mark.asyncio
async def test_open_provider_is_skipped(monkeypatch):
    circuit = CIRCUITS["mock-openai"]

    open_circuit(circuit)

    async def unexpected_call(request):
        pytest.fail("Open circuit provider was called")

    monkeypatch.setattr(
        PROVIDERS["mock-openai"],
        "complete",
        unexpected_call,
    )

    from gateway.schemas import ChatCompletionRequest
    from routing.engine import routing_engine

    result = await routing_engine.route(
        ChatCompletionRequest(
            model="relay-auto",
            messages=[
                {
                    "role": "user",
                    "content": "Test fallback routing",
                }
            ],
        )
    )

    assert result.provider == "mock-anthropic"
    assert result.attempts[0]["status"] == "skipped"


def test_provider_status_endpoint():
    response = client.get("/v1/providers/status")

    assert response.status_code == 200

    providers = response.json()["providers"]

    assert len(providers) == len(PROVIDERS)
    assert all(
        provider["state"] == "closed"
        for provider in providers
    )
