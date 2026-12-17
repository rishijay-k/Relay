from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from gateway.main import app
from security.dependencies import authenticate_request
from security.identity import AuthenticatedIdentity


class FakeUsageService:

    def __init__(self):
        self.calls = []

    async def daily_usage(
        self, organization_id, days
    ):

        self.calls.append(
            (organization_id, days)
        )

        return [
            {
                "date": "2026-01-01",
                "is_simulated": True,
                "requests": 2,
                "prompt_tokens": 10,
                "completion_tokens": 20,
                "total_tokens": 30,
            }
        ]


class UnavailableUsageService:

    async def daily_usage(self, *args):
        raise OperationalError("Unavailable")


@pytest.mark.parametrize(
    "role",
    ["admin", "developer", "viewer"],
)
def test_tenant_scoped_analytics(
    monkeypatch, role
):

    organization_id = uuid4()
    other_organization = uuid4()

    service = FakeUsageService()

    async def authenticate():

        return AuthenticatedIdentity(
            key_id=uuid4(),
            organization_id=organization_id,
            organization_name="analytics-test",
            role=role,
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
        "tenant_usage_service",
        service,
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/usage",
        params={
            "days": 7,
            "organization_id": str(
                other_organization
            ),
        },
    )

    assert response.status_code == 200

    assert service.calls == [
        (organization_id, 7)
    ]

    data = response.json()

    assert data["organization_id"] == str(
        organization_id
    )

    assert data["total_requests"] == 2
    assert data["total_tokens"] == 30


def test_anonymous_analytics_blocked(
    monkeypatch,
):

    monkeypatch.delitem(
        app.dependency_overrides,
        authenticate_request,
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/usage"
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "service",
    [None, UnavailableUsageService()],
)
def test_analytics_unavailable(
    monkeypatch, service
):

    monkeypatch.setattr(
        app.state,
        "tenant_usage_service",
        service,
        raising=False,
    )

    response = TestClient(app).get(
        "/v1/analytics/usage"
    )

    assert response.status_code == 503


def test_invalid_analytics_window():

    response = TestClient(app).get(
        "/v1/analytics/usage?days=91"
    )

    assert response.status_code == 422
