from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from gateway.main import app
from security.dependencies import authenticate_request
from security.identity import (
    AuthenticatedIdentity,
    AuthenticationError,
)

client = TestClient(app)


def payload():
    return {
        "model": "mock-openai",
        "messages": [
            {
                "role": "user",
                "content": "Authentication test",
            }
        ],
    }


class FakeAuthenticationService:

    def __init__(self, role="developer"):
        self.role = role

    async def authenticate(self, api_key):

        if api_key != "valid-test-key":
            raise AuthenticationError(
                "Invalid credentials"
            )

        return AuthenticatedIdentity(
            key_id=uuid4(),
            organization_id=uuid4(),
            organization_name="test-org",
            role=self.role,
            rate_limit_capacity=10,
            rate_limit_refill=2.0,
            daily_token_budget=100000,
        )


class UnavailableAuthenticationService:

    async def authenticate(self, api_key):
        raise OperationalError(
            "Database unavailable"
        )


@pytest.fixture(autouse=True)
def real_authentication_dependency(
    isolate_authentication,
):

    app.dependency_overrides.pop(
        authenticate_request,
        None,
    )

    original = getattr(
        app.state,
        "authentication_service",
        None,
    )

    app.state.authentication_service = (
        FakeAuthenticationService()
    )

    try:
        yield
    finally:
        app.state.authentication_service = original


def test_missing_api_key():

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
    )

    assert response.status_code == 401


def test_invalid_api_key():

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
        headers={
            "Authorization": "Bearer invalid-key",
        },
    )

    assert response.status_code == 401


def test_valid_developer_key():

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
        headers={
            "Authorization": "Bearer valid-test-key",
        },
    )

    assert response.status_code == 200


def test_valid_admin_key():

    app.state.authentication_service = (
        FakeAuthenticationService("admin")
    )

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
        headers={
            "Authorization": "Bearer valid-test-key",
        },
    )

    assert response.status_code == 200


def test_viewer_access_denied():

    app.state.authentication_service = (
        FakeAuthenticationService("viewer")
    )

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
        headers={
            "Authorization": "Bearer valid-test-key",
        },
    )

    assert response.status_code == 403


def test_authentication_outage():

    app.state.authentication_service = (
        UnavailableAuthenticationService()
    )

    response = client.post(
        "/v1/chat/completions",
        json=payload(),
        headers={
            "Authorization": "Bearer valid-test-key",
        },
    )

    assert response.status_code == 503


def test_health_remains_public():

    response = client.get("/health")

    assert response.status_code == 200
