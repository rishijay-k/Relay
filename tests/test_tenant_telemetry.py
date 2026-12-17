from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from gateway.main import app
from security.dependencies import authenticate_request
from security.identity import AuthenticatedIdentity


class RecordingWriter:

    def __init__(self):
        self.events = []

    async def write(self, event):
        self.events.append(event)
        return True


@pytest.mark.parametrize("tenant", ["tenant-a", "tenant-b"])
def test_tenant_attribution(tenant):
    organization_id = uuid4()
    writer = RecordingWriter()

    identity = AuthenticatedIdentity(
        key_id=uuid4(),
        organization_id=organization_id,
        organization_name=tenant,
        role="developer",
        rate_limit_capacity=10,
        rate_limit_refill=2.0,
        daily_token_budget=100000,
    )

    async def authenticate():
        return identity

    previous_writer = getattr(
        app.state, "event_writer", None
    )

    previous_overrides = app.dependency_overrides.copy()

    app.state.event_writer = writer

    app.dependency_overrides[
        authenticate_request
    ] = authenticate

    try:
        response = TestClient(app).post(
            "/v1/chat/completions",
            json={
                "model": "mock-openai",
                "messages": [
                    {
                        "role": "user",
                        "content": "Tenant regression test",
                    }
                ],
            },
        )

        assert response.status_code == 200
        assert len(writer.events) == 1

        event = writer.events[0]

        assert event.organization_id == organization_id

        assert event.total_tokens == (
            response.json()["usage"]["total_tokens"]
        )

        assert response.headers["X-Relay-Request-ID"] == str(
            event.request_id
        )

    finally:
        app.state.event_writer = previous_writer
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
