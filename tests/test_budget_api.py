from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from gateway.main import app
from gateway.routes import routing_engine


class FakeBudget:

    def __init__(self, mode="normal"):
        self.mode = mode
        self.reservation_id = uuid4()
        self.reservations = []
        self.settlements = []

    async def reserve(
        self, organization_id, requested_tokens
    ):

        self.reservations.append(
            (organization_id, requested_tokens)
        )

        if self.mode == "reserve-error":
            raise OperationalError("Unavailable")

        if self.mode == "denied":
            return None

        return self.reservation_id

    async def settle(
        self, reservation_id, actual_tokens
    ):

        self.settlements.append(
            (reservation_id, actual_tokens)
        )

        if self.mode == "settle-error":
            raise OperationalError("Unavailable")

        return True


def request_inference():

    return TestClient(app).post(
        "/v1/chat/completions",
        json={
            "model": "mock-openai",
            "messages": [
                {
                    "role": "user",
                    "content": "Budget verification",
                }
            ],
            "max_tokens": 100,
        },
    )


async def forbidden_route(*args, **kwargs):
    raise AssertionError(
        "Provider must not be called"
    )


def test_budget_reservation_and_settlement(
    monkeypatch,
):

    budget = FakeBudget()

    monkeypatch.setattr(
        app.state,
        "token_budget_service",
        budget,
    )

    response = request_inference()

    assert response.status_code == 200
    assert len(budget.reservations) == 1
    assert len(budget.settlements) == 1

    assert budget.reservations[0][1] >= 100

    assert budget.settlements[0] == (
        budget.reservation_id,
        response.json()["usage"]["total_tokens"],
    )

    assert response.headers[
        "X-Relay-Reservation-ID"
    ] == str(budget.reservation_id)


@pytest.mark.parametrize(
    ("mode", "expected_status"),
    [
        ("denied", 429),
        ("reserve-error", 503),
    ],
)
def test_budget_rejection(
    monkeypatch, mode, expected_status
):

    budget = FakeBudget(mode)

    monkeypatch.setattr(
        app.state,
        "token_budget_service",
        budget,
    )

    monkeypatch.setattr(
        routing_engine,
        "route",
        forbidden_route,
    )

    response = request_inference()

    assert response.status_code == expected_status
    assert len(budget.reservations) == 1
    assert not budget.settlements


def test_missing_budget_service(monkeypatch):

    monkeypatch.setattr(
        app.state,
        "token_budget_service",
        None,
    )

    monkeypatch.setattr(
        routing_engine,
        "route",
        forbidden_route,
    )

    assert request_inference().status_code == 503


def test_budget_settlement_failure(monkeypatch):

    budget = FakeBudget("settle-error")

    monkeypatch.setattr(
        app.state,
        "token_budget_service",
        budget,
    )

    response = request_inference()

    assert response.status_code == 503
    assert len(budget.reservations) == 1
    assert len(budget.settlements) == 1


def test_failed_inference_retains_reservation(
    monkeypatch,
):

    budget = FakeBudget()

    async def failed_route(*args, **kwargs):
        raise RuntimeError("Inference failure")

    monkeypatch.setattr(
        app.state,
        "token_budget_service",
        budget,
    )

    monkeypatch.setattr(
        routing_engine,
        "route",
        failed_route,
    )

    with pytest.raises(
        RuntimeError,
        match="Inference failure",
    ):
        request_inference()

    assert len(budget.reservations) == 1
    assert not budget.settlements
