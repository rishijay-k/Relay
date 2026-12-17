from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from analytics.predictive.anomaly import detect_usage_anomaly
from analytics.predictive.forecast import DailyUsage
from gateway.main import app
from security.dependencies import authenticate_request
from security.identity import AuthenticatedIdentity


def history(values):
    return [
        DailyUsage(
            day=date(2026, 1, 1)
            + timedelta(days=index),
            tokens=value,
        )
        for index, value in enumerate(values)
    ]


def test_insufficient_history():
    result = detect_usage_anomaly(
        history([100] * 10)
    )

    assert result["status"] == "insufficient_data"
    assert result["classification"] == "unknown"


def test_insufficient_activity():
    result = detect_usage_anomaly(
        history([0] * 10 + [100] * 5)
    )

    assert result["status"] == "insufficient_data"


@pytest.mark.parametrize(
    ("observed", "expected"),
    [
        (110, "normal"),
        (200, "high_usage"),
        (20, "low_usage"),
    ],
)
def test_anomaly_classification(observed, expected):
    result = detect_usage_anomaly(
        history([100] * 14 + [observed])
    )

    assert result["status"] == "ready"
    assert result["classification"] == expected
    assert result["baseline_tokens"] == 100
    assert result["lower_threshold"] == 75
    assert result["upper_threshold"] == 125


def test_missing_day_rejected():
    values = history([100] * 16)
    values.pop(5)

    with pytest.raises(ValueError):
        detect_usage_anomaly(values)


def test_negative_tokens_rejected():
    with pytest.raises(ValueError):
        detect_usage_anomaly(
            history([100] * 14 + [-1])
        )


class FakeHistoryService:

    def __init__(self):
        self.calls = []

    async def load(self, organization_id):
        self.calls.append(organization_id)
        return history([100] * 14 + [200])


class UnavailableHistoryService:

    async def load(self, organization_id):
        raise OperationalError("Unavailable")


def test_tenant_anomaly_api(monkeypatch):

    org_id = uuid4()
    service = FakeHistoryService()

    async def authenticate():
        return AuthenticatedIdentity(
            key_id=uuid4(),
            organization_id=org_id,
            organization_name="anomaly-test",
            role="viewer",
            rate_limit_capacity=10,
            rate_limit_refill=2.0,
            daily_token_budget=100000,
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
        "/v1/analytics/anomalies",
        params={
            "organization_id": str(uuid4()),
        },
    )

    assert response.status_code == 200
    assert service.calls == [org_id]

    data = response.json()

    assert data["organization_id"] == str(org_id)
    assert data["classification"] == "high_usage"


def test_anonymous_anomaly_access(monkeypatch):

    monkeypatch.delitem(
        app.dependency_overrides,
        authenticate_request,
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/anomalies"
    )

    assert response.status_code == 401


def test_anomaly_service_unavailable(monkeypatch):

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        UnavailableHistoryService(),
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/anomalies"
    )

    assert response.status_code == 503
