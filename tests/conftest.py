import pytest

from gateway.main import app
from governance.rate_limiter import RateLimitResult
from routing.circuits import reset_all_circuits


@pytest.fixture(autouse=True)
def isolate_circuit_state():
    reset_all_circuits()

    yield

    reset_all_circuits()


class AllowAllRateLimiter:

    async def acquire(self, identity):
        return RateLimitResult(
            allowed=True,
            remaining=9,
            retry_after_ms=0,
            limit=10,
        )


@pytest.fixture(autouse=True)
def isolate_rate_limiter(monkeypatch):
    original = getattr(
        app.state,
        "rate_limiter",
        None,
    )

    app.state.rate_limiter = AllowAllRateLimiter()

    try:
        yield

    finally:
        monkeypatch.undo()
        app.state.rate_limiter = original


@pytest.fixture(autouse=True)
def isolate_authentication():
    from uuid import UUID

    from security.dependencies import authenticate_request
    from security.identity import AuthenticatedIdentity

    async def authenticated_test_identity():
        return AuthenticatedIdentity(
            key_id=UUID(int=1),
            organization_id=UUID(int=2),
            organization_name="relay-test",
            role="developer",
            rate_limit_capacity=10,
            rate_limit_refill=2.0,
            daily_token_budget=100000,
        )

    original = app.dependency_overrides.copy()

    app.dependency_overrides[
        authenticate_request
    ] = authenticated_test_identity

    try:
        yield
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original)


@pytest.fixture(autouse=True)
def isolate_token_budget():
    from uuid import uuid4

    class AllowAllTokenBudget:

        async def reserve(
            self, organization_id, requested_tokens
        ):
            return uuid4()

        async def settle(
            self, reservation_id, actual_tokens
        ):
            return True

    original = getattr(
        app.state, "token_budget_service", None
    )

    app.state.token_budget_service = (
        AllowAllTokenBudget()
    )

    try:
        yield
    finally:
        app.state.token_budget_service = original
