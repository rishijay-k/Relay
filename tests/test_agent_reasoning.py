import json

import httpx
import pytest

from agents.reasoning import prioritize_findings


def report():

    return {
        "findings": [
            {
                "code": "budget_risk",
                "severity": "high",
                "summary": "Budget pressure",
                "evidence": {"utilization": 110},
            },
            {
                "code": "latency_risk",
                "severity": "high",
                "summary": "Latency pressure",
                "evidence": {"p95_ms": 3500},
            },
            {
                "code": "usage_anomaly",
                "severity": "medium",
                "summary": "Unusual consumption",
                "evidence": {"tokens": 200},
            },
        ],
    }


def invoke(handler, evidence=None):

    with httpx.Client(
        base_url="http://127.0.0.1:8010",
        transport=httpx.MockTransport(handler),
        headers={
            "Authorization": "Bearer test-key",
        },
    ) as client:

        return prioritize_findings(
            report() if evidence is None else evidence,
            client,
        )


def model_response(content):

    return httpx.Response(
        200,
        json={
            "choices": [
                {
                    "message": {
                        "content": content,
                    },
                },
            ],
        },
    )


def test_valid_model_prioritization():

    def handler(request):

        assert request.url.path == "/v1/chat/completions"

        assert request.headers["Authorization"] == (
            "Bearer test-key"
        )

        payload = json.loads(request.content)

        assert payload["model"] == "ollama-qwen3"

        return model_response(json.dumps({
            "priority_order": [
                "latency_risk",
                "budget_risk",
                "usage_anomaly",
            ],
        }))

    result = invoke(handler)

    assert result["status"] == "model_prioritized"
    assert result["model_output_validated"]

    assert result["ordered_findings"][0]["code"] == (
        "latency_risk"
    )

    assert result["automatic_remediation"] is False


@pytest.mark.parametrize("count", [0, 1])
def test_unnecessary_inference_skipped(count):

    def forbidden(request):
        raise AssertionError("Model must not be called")

    evidence = report()
    evidence["findings"] = evidence["findings"][:count]

    result = invoke(forbidden, evidence)

    assert result["status"] == "not_needed"


@pytest.mark.parametrize(
    "order",
    [
        ["budget_risk", "latency_risk", "invented"],
        ["budget_risk", "budget_risk", "usage_anomaly"],
        ["budget_risk", "latency_risk"],
        ["usage_anomaly", "budget_risk", "latency_risk"],
    ],
)
def test_invalid_prioritization_rejected(order):

    def handler(request):
        return model_response(json.dumps({
            "priority_order": order,
        }))

    result = invoke(handler)

    assert result["status"] == "fallback"
    assert result["model_output_validated"] is False
    assert result["ordered_findings"] == report()["findings"]


def test_invalid_json_rejected():

    result = invoke(
        lambda request: model_response("Not valid JSON")
    )

    assert result["status"] == "fallback"


@pytest.mark.parametrize("status", [429, 503])
def test_gateway_failure_fallback(status):

    result = invoke(
        lambda request: httpx.Response(status)
    )

    assert result["status"] == "fallback"
    assert result["ordered_findings"] == report()["findings"]


def test_network_failure_fallback():

    def handler(request):
        raise httpx.ConnectError("Unavailable")

    result = invoke(handler)

    assert result["status"] == "fallback"
