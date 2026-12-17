from fastapi.testclient import TestClient

from gateway.main import app
from governance.rate_limiter import (
    RateLimiterUnavailableError,
    RateLimitResult,
)
from providers.registry import PROVIDERS

client = TestClient(app)


def payload():
    return {
        "model": "mock-openai",
        "messages": [
            {
                "role": "user",
                "content": "Explain distributed systems",
            }
        ],
    }


class RejectingLimiter:

    async def acquire(self, identity):
        return RateLimitResult(
            allowed=False,
            remaining=0,
            retry_after_ms=1500,
            limit=10,
        )


class UnavailableLimiter:

    async def acquire(self, identity):
        raise RateLimiterUnavailableError(
            "Redis unavailable"
        )


def test_rate_limit_headers():
    response = client.post(
        "/v1/chat/completions",
        json=payload(),
    )

    assert response.status_code == 200
    assert response.headers["X-RateLimit-Limit"] == "10"
    assert response.headers["X-RateLimit-Remaining"] == "9"


def test_rate_limit_rejection(monkeypatch):
    monkeypatch.setattr(
        app.state,
        "rate_limiter",
        RejectingLimiter(),
    )

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
    )

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "2"
    assert response.headers["X-RateLimit-Remaining"] == "0"


def test_redis_failure_is_fail_closed(monkeypatch):
    monkeypatch.setattr(
        app.state,
        "rate_limiter",
        UnavailableLimiter(),
    )

    async def forbidden_call(request):
        raise AssertionError(
            "Request reached provider during Redis outage"
        )

    monkeypatch.setattr(
        PROVIDERS["mock-openai"],
        "complete",
        forbidden_call,
    )

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
    )

    assert response.status_code == 503


def test_rejected_request_never_reaches_provider(monkeypatch):
    monkeypatch.setattr(
        app.state,
        "rate_limiter",
        RejectingLimiter(),
    )

    async def forbidden_call(request):
        raise AssertionError(
            "Rejected request reached provider"
        )

    monkeypatch.setattr(
        PROVIDERS["mock-openai"],
        "complete",
        forbidden_call,
    )

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
    )

    assert response.status_code == 429
