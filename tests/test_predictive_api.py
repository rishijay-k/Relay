from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from analytics.predictive.forecast import DailyUsage
from gateway.main import app
from security.dependencies import authenticate_request
from security.identity import AuthenticatedIdentity


class FakeHistoryService:

    def __init__(self, tokens=100, days=14):
        self.calls = []
        self.tokens = tokens
        self.days = days

    async def load(self, organization_id):

        self.calls.append(organization_id)

        return [
            DailyUsage(
                day=date(2026, 1, 1)
                + timedelta(days=index),
                tokens=self.tokens,
            )
            for index in range(self.days)
        ]


class UnavailableHistoryService:

    async def load(self, organization_id):
        raise OperationalError("Unavailable")


@pytest.mark.parametrize(
    ("role", "tokens", "expected_risk"),
    [
        ("admin", 50, "below_budget"),
        ("developer", 80, "near_budget"),
        ("viewer", 120, "at_or_above_budget"),
    ],
)
def test_predictive_access_and_budget_risk(
    monkeypatch, role, tokens, expected_risk
):

    org_id = uuid4()
    service = FakeHistoryService(tokens=tokens)

    async def authenticate():

        return AuthenticatedIdentity(
            key_id=uuid4(),
            organization_id=org_id,
            organization_name="forecast-test",
            role=role,
            rate_limit_capacity=10,
            rate_limit_refill=2.0,
            daily_token_budget=100,
        )

    monkeypatch.setitem(
        app.dependency_overrides,
        authenticate_request,
        authenticate,
    )

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        service,
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/forecast",
        params={
            "horizon": 7,
            "organization_id": str(uuid4()),
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert service.calls == [org_id]
    assert data["organization_id"] == str(org_id)
    assert data["status"] == "ready"
    assert len(data["forecast"]) == 7

    assert data["budget_risk"]["risk"] == (
        expected_risk
    )

    assert data["expected_daily_tokens"] == tokens

    assert data["backtest_mae_tokens"] == 0


def test_insufficient_forecast_data(monkeypatch):

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        FakeHistoryService(days=0),
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/forecast"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "insufficient_data"
    assert data["forecast"] == []
    assert data["budget_risk"]["risk"] == "unknown"


def test_invalid_forecast_horizon():

    response = TestClient(app).get(
        "/v1/analytics/forecast?horizon=31"
    )

    assert response.status_code == 422


def test_forecast_service_unavailable(monkeypatch):

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        UnavailableHistoryService(),
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/forecast"
    )

    assert response.status_code == 503


def test_anonymous_forecast_blocked(monkeypatch):

    monkeypatch.delitem(
        app.dependency_overrides,
        authenticate_request,
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/forecast"
    )

    assert response.status_code == 401
