import pytest
from pydantic import ValidationError

from analytics.events import (
    ProviderAttemptEvent,
    RequestEvent,
)


def make_event(**overrides):
    values = {
        "requested_model": "relay-local",
        "served_model": "ollama-qwen3",
        "provider": "ollama-qwen3",
        "status_code": 200,
        "prompt_tokens": 20,
        "completion_tokens": 80,
        "latency_ms": 150.0,
        "is_simulated": False,
    }

    values.update(overrides)

    return RequestEvent(**values)


def test_total_token_accounting():
    event = make_event()

    assert event.total_tokens == 100


def test_unique_request_identity():
    first = make_event()
    second = make_event()

    assert first.request_id != second.request_id


def test_negative_tokens_rejected():
    with pytest.raises(ValidationError):
        make_event(prompt_tokens=-1)


def test_negative_latency_rejected():
    with pytest.raises(ValidationError):
        make_event(latency_ms=-10)


def test_infinite_latency_rejected():
    with pytest.raises(ValidationError):
        make_event(latency_ms=float("inf"))


def test_invalid_http_status_rejected():
    with pytest.raises(ValidationError):
        make_event(status_code=999)


def test_invalid_provider_status_rejected():
    with pytest.raises(ValidationError):
        ProviderAttemptEvent(
            provider="mock-openai",
            attempt_number=1,
            status="unknown",
            latency_ms=10,
        )


def test_invalid_attempt_number_rejected():
    with pytest.raises(ValidationError):
        ProviderAttemptEvent(
            provider="mock-openai",
            attempt_number=0,
            status="success",
            latency_ms=10,
        )
