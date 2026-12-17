from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from agents.investigation import build_investigation
from gateway.main import app
from security.dependencies import authenticate_request


def evidence(
    budget="below_budget",
    anomaly="normal",
    latency="below_slo",
):
    return (
        {"status": "ready"},
        {
            "status": "ready",
            "classification": anomaly,
            "observed_tokens": 200,
            "baseline_tokens": 100,
        },
        {
            "status": "ready",
            "slo_risk": latency,
            "expected_daily_p95_ms": 3500,
            "slo_ms": 3000,
        },
        {
            "risk": budget,
            "daily_budget": 100000,
            "projected_utilization_percent": 110,
        },
    )


def test_insufficient_evidence():

    unknown = {"status": "insufficient_data"}

    result = build_investigation(
        unknown, unknown, unknown, {}
    )

    assert result["conclusion"] == "unknown"
    assert result["completed_checks"] == 0
    assert result["finding_count"] == 0


def test_normal_operation():

    result = build_investigation(*evidence())

    assert result["status"] == "complete"
    assert result["conclusion"] == "no_signals_detected"
    assert result["finding_count"] == 0
    assert result["automatic_remediation"] is False


def test_multiple_risks():

    result = build_investigation(
        *evidence(
            budget="at_or_above_budget",
            anomaly="high_usage",
            latency="at_or_above_slo",
        )
    )

    assert result["conclusion"] == "attention_required"
    assert result["finding_count"] == 3

    assert [
        item["severity"]
        for item in result["findings"]
    ] == ["high", "high", "medium"]

    assert result["root_cause_confirmed"] is False


@pytest.mark.parametrize(
    ("risk", "conclusion"),
    [
        ("below_budget", "inconclusive"),
        ("near_budget", "attention_required"),
    ],
)
def test_partial_evidence(risk, conclusion):

    forecast, anomaly, _, budget = evidence(
        budget=risk
    )

    result = build_investigation(
        forecast,
        anomaly,
        {"status": "insufficient_data"},
        budget,
    )

    assert result["status"] == "partial"
    assert result["completed_checks"] == 2
    assert result["conclusion"] == conclusion


class FakeInvestigationService:

    def __init__(self, unavailable=False):
        self.calls = []
        self.unavailable = unavailable

    async def load(self, organization_id):
        self.calls.append(
            ("usage", organization_id)
        )

        if self.unavailable:
            raise OperationalError("Unavailable")

        return []

    async def load_latency(
        self, organization_id, provider, as_of
    ):
        self.calls.append(
            ("latency", organization_id, provider)
        )

        return []


def get_report(**params):

    return TestClient(app).get(
        "/v1/analytics/investigation",
        params={
            "provider": "ollama-qwen3",
            **params,
        },
    )


def test_tenant_investigation(monkeypatch):

    service = FakeInvestigationService()

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        service,
        raising=False,
    )

    foreign_id = uuid4()

    response = get_report(
        organization_id=str(foreign_id)
    )

    assert response.status_code == 200

    result = response.json()

    assert result["organization_id"] != str(foreign_id)

    assert len(service.calls) == 2

    assert str(service.calls[0][1]) == (
        result["organization_id"]
    )

    assert service.calls[0][1] == service.calls[1][1]
    assert service.calls[1][2] == "ollama-qwen3"
    assert result["conclusion"] == "unknown"
    assert result["mode"] == "read_only"


def test_anonymous_investigation(monkeypatch):

    monkeypatch.delitem(
        app.dependency_overrides,
        authenticate_request,
        raising=False,
    )

    assert get_report().status_code == 401


@pytest.mark.parametrize(
    "service",
    [None, FakeInvestigationService(unavailable=True)],
)
def test_unavailable_evidence_service(
    monkeypatch, service
):

    monkeypatch.setattr(
        app.state,
        "forecast_history_service",
        service,
        raising=False,
    )

    assert get_report().status_code == 503


def test_invalid_provider():

    assert get_report(provider="").status_code == 422
