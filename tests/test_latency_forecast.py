from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from analytics.predictive.latency import (
    DailyLatency,
    forecast_latency,
)
from gateway.main import app
from security.dependencies import authenticate_request

AS_OF = date(2026, 2, 1)


def history(values, as_of=AS_OF, count=10):

    return [
        DailyLatency(
            day=as_of - timedelta(
                days=len(values) - index
            ),
            request_count=count,
            p95_ms=value,
        )
        for index, value in enumerate(values)
    ]


def test_constant_latency():

    result = forecast_latency(
        history([1000] * 14),
        AS_OF,
    )

    assert result["status"] == "ready"
    assert result["expected_daily_p95_ms"] == 1000
    assert result["backtest_mae_ms"] == 0
    assert result["slo_risk"] == "below_slo"
    assert len(result["forecast"]) == 7
    assert result["forecast"][0]["date"] == (
        AS_OF.isoformat()
    )


def test_growing_latency():

    result = forecast_latency(
        history([i * 100 for i in range(1, 15)]),
        AS_OF,
        slo_ms=1000,
    )

    assert result["expected_daily_p95_ms"] == 1100
    assert result["backtest_mae_ms"] == 400
    assert result["slo_risk"] == "at_or_above_slo"


@pytest.mark.parametrize(
    "scenario",
    ["missing_day", "low_sample", "stale"],
)
def test_insufficient_latency_history(scenario):

    values = history([1000] * 14)

    if scenario == "missing_day":
        values.pop(5)

    elif scenario == "low_sample":
        values = history([1000] * 14, count=4)

    else:
        values = history(
            [1000] * 14,
            as_of=AS_OF - timedelta(days=1),
        )

    result = forecast_latency(values, AS_OF)

    assert result["status"] == "insufficient_data"
    assert result["forecast"] == []
    assert result["slo_risk"] == "unknown"


@pytest.mark.parametrize(
    "scenario",
    ["duplicate", "negative"],
)
def test_invalid_observations(scenario):

    values = history([1000] * 14)

    if scenario == "duplicate":
        values.append(values[-1])

    else:
        values = history([1000] * 13 + [-1])

    with pytest.raises(ValueError):
        forecast_latency(values, AS_OF)


class FakeLatencyService:

    def __init__(self, mode="ready"):
        self.mode = mode
        self.calls = []

    async def load_latency(
        self,
        organization_id,
        provider,
        as_of,
    ):

        self.calls.append(
            (organization_id, provider)
        )

        if self.mode == "unavailable":
            raise OperationalError("Unavailable")

        if self.mode == "empty":
            return []

        return history(
            [2500] * 14,
            as_of=as_of,
        )


def get_forecast(**params):

    return TestClient(app).get(
        "/v1/analytics/latency-forecast",
        params={
            "provider": "ollama-qwen3",
            **params,
        },
    )


def test_tenant_latency_forecast(monkeypatch):

    service = FakeLatencyService()

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        service,
        raising=False,
    )

    foreign_id = uuid4()

    response = get_forecast(
        organization_id=str(foreign_id)
    )

    assert response.status_code == 200

    data = response.json()

    assert data["organization_id"] != str(foreign_id)

    assert len(service.calls) == 1

    org, provider = service.calls[0]

    assert str(org) == data["organization_id"]
    assert provider == "ollama-qwen3"
    assert data["slo_risk"] == "near_slo"
    assert data["expected_daily_p95_ms"] == 2500


def test_empty_latency_forecast(monkeypatch):

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        FakeLatencyService("empty"),
        raising=False,
    )

    response = get_forecast()

    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_data"


def test_anonymous_latency_access(monkeypatch):

    monkeypatch.delitem(
        app.dependency_overrides,
        authenticate_request,
        raising=False,
    )

    assert get_forecast().status_code == 401


def test_latency_service_unavailable(monkeypatch):

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        FakeLatencyService("unavailable"),
        raising=False,
    )

    assert get_forecast().status_code == 503


@pytest.mark.parametrize(
    "params",
    [
        {"horizon": 31},
        {"slo_ms": 0},
        {"provider": ""},
    ],
)
def test_invalid_latency_parameters(params):

    assert get_forecast(**params).status_code == 422
