from uuid import uuid4

import httpx
import pytest

from agents.orchestrator import run_workflow

ORG_ID = str(uuid4())


def invoke(handler, focus="full", provider="ollama-qwen3"):

    with httpx.Client(
        base_url="http://127.0.0.1:8010",
        transport=httpx.MockTransport(handler),
        headers={
            "Authorization": "Bearer test-key",
        },
    ) as client:

        return run_workflow(
            client,
            focus=focus,
            provider=provider,
        )


@pytest.mark.parametrize(
    ("focus", "paths"),
    [
        (
            "budget",
            [
                "/v1/analytics/forecast",
                "/v1/analytics/anomalies",
            ],
        ),
        (
            "performance",
            [
                "/v1/analytics/latency-forecast",
            ],
        ),
        (
            "full",
            [
                "/v1/analytics/forecast",
                "/v1/analytics/anomalies",
                "/v1/analytics/latency-forecast",
            ],
        ),
    ],
)
def test_bounded_tool_planning(focus, paths):

    calls = []

    def handler(request):

        calls.append(request.url.path)

        assert request.method == "GET"
        assert request.headers["Authorization"] == (
            "Bearer test-key"
        )

        return httpx.Response(
            200,
            json={
                "organization_id": ORG_ID,
                "status": "insufficient_data",
            },
        )

    result = invoke(handler, focus=focus)

    assert calls == paths
    assert result["executed_tools"] == len(paths)
    assert result["organization_id"] == ORG_ID
    assert result["ready_tools"] == 0
    assert result["reasoning"]["status"] == "not_needed"


def forbidden(request):
    raise AssertionError("Request must not execute")


def test_unknown_focus_rejected():

    with pytest.raises(ValueError):
        invoke(forbidden, focus="arbitrary_command")


def test_invalid_provider_rejected():

    with pytest.raises(ValueError):
        invoke(forbidden, provider="")


def test_cross_tenant_evidence_rejected():

    calls = []

    def handler(request):

        calls.append(request.url.path)

        tenant = (
            ORG_ID if len(calls) == 1
            else str(uuid4())
        )

        return httpx.Response(
            200,
            json={
                "organization_id": tenant,
                "status": "insufficient_data",
            },
        )

    with pytest.raises(
        ValueError,
        match="Tenant evidence mismatch",
    ):
        invoke(handler)

    assert len(calls) == 2


@pytest.mark.parametrize("status", [401, 503])
def test_tool_failure_stops_workflow(status):

    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(status)

    with pytest.raises(httpx.HTTPStatusError):
        invoke(handler)

    assert len(calls) == 1


def test_invalid_evidence_rejected():

    def handler(request):

        return httpx.Response(
            200,
            json={
                "organization_id": ORG_ID,
                "status": "invented_status",
            },
        )

    with pytest.raises(
        ValueError,
        match="Invalid evidence status",
    ):
        invoke(handler)


def test_agent_reasoning_orchestration():

    calls = []

    def handler(request):

        path = request.url.path
        calls.append(path)

        common = {
            "organization_id": ORG_ID,
            "status": "ready",
        }

        if path == "/v1/analytics/forecast":

            return httpx.Response(
                200,
                json={
                    **common,
                    "budget_risk": {
                        "risk": "near_budget",
                        "daily_budget": 1000,
                        "projected_utilization_percent": 90,
                    },
                },
            )

        if path == "/v1/analytics/anomalies":

            return httpx.Response(
                200,
                json={
                    **common,
                    "classification": "high_usage",
                    "observed_tokens": 180,
                    "baseline_tokens": 100,
                },
            )

        if path == "/v1/chat/completions":

            return httpx.Response(
                200,
                json={
                    "choices": [{
                        "message": {
                            "content": (
                                '{"priority_order":'
                                '["usage_anomaly",'
                                '"budget_risk"]}'
                            ),
                        },
                    }],
                },
            )

        raise AssertionError("Unexpected tool call")

    result = invoke(handler, focus="budget")

    assert result["ready_tools"] == 2
    assert result["investigation"]["finding_count"] == 2

    assert result["reasoning"]["status"] == (
        "model_prioritized"
    )

    assert result["reasoning"]["model_output_validated"]

    assert result["reasoning"]["ordered_findings"][0][
        "code"
    ] == "usage_anomaly"

    assert calls == [
        "/v1/analytics/forecast",
        "/v1/analytics/anomalies",
        "/v1/chat/completions",
    ]
