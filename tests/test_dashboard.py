from fastapi.testclient import TestClient

from gateway.main import app


def test_dashboard_available():

    response = TestClient(app).get("/dashboard")

    assert response.status_code == 200

    assert response.headers["content-type"].startswith(
        "text/html"
    )

    assert "Infrastructure overview" in response.text
    assert "Organization API key" in response.text


def test_dashboard_security_headers():

    response = TestClient(app).get("/dashboard")

    policy = response.headers[
        "content-security-policy"
    ]

    assert "frame-ancestors 'none'" in policy
    assert "connect-src 'self'" in policy
    assert "unsafe-inline" not in policy
    assert response.headers["cache-control"] == "no-store"


def test_dashboard_nonce_rotates():

    client = TestClient(app)

    first = client.get("/dashboard")
    second = client.get("/dashboard")

    header = "content-security-policy"

    assert first.headers[header] != second.headers[header]

    assert "__RELAY_NONCE__" not in first.text
    assert "RELAY_DEV_API_KEY" not in first.text
