from uuid import UUID

import httpx

from agents.investigation import build_investigation
from agents.reasoning import prioritize_findings

TOOL_PATHS = {
    "consumption_forecast": "/v1/analytics/forecast",
    "usage_anomaly": "/v1/analytics/anomalies",
    "latency_forecast": "/v1/analytics/latency-forecast",
}

PLANS = {
    "budget": (
        "consumption_forecast",
        "usage_anomaly",
    ),
    "performance": (
        "latency_forecast",
    ),
    "full": (
        "consumption_forecast",
        "usage_anomaly",
        "latency_forecast",
    ),
}


def run_workflow(
    client: httpx.Client,
    focus: str = "full",
    provider: str = "ollama-qwen3",
) -> dict:

    if focus not in PLANS:
        raise ValueError("Unsupported investigation objective")

    if not provider.strip() or len(provider) > 100:
        raise ValueError("Invalid provider")

    plan = PLANS[focus]

    evidence = {
        name: {"status": "not_requested"}
        for name in TOOL_PATHS
    }

    trace = []
    organization_id = None

    for tool in plan:

        params = (
            {"provider": provider}
            if tool == "latency_forecast"
            else {}
        )

        response = client.get(
            TOOL_PATHS[tool],
            params=params,
        )

        response.raise_for_status()

        data = response.json()

        if not isinstance(data, dict):
            raise TypeError("Invalid tool response")

        tenant_id = UUID(data["organization_id"])

        if organization_id is None:
            organization_id = tenant_id

        elif organization_id != tenant_id:
            raise ValueError("Tenant evidence mismatch")

        if data.get("status") not in {
            "ready",
            "insufficient_data",
        }:
            raise ValueError("Invalid evidence status")

        evidence[tool] = data

        trace.append({
            "tool": tool,
            "http_status": response.status_code,
            "evidence_status": data["status"],
        })

    forecast = evidence["consumption_forecast"]
    anomaly = evidence["usage_anomaly"]
    latency = evidence["latency_forecast"]

    report = build_investigation(
        forecast=forecast,
        anomaly=anomaly,
        latency=latency,
        budget_risk=forecast.get("budget_risk", {}),
    )

    reasoning = prioritize_findings(
        report,
        client,
    )

    ready_tools = sum(
        evidence[name]["status"] == "ready"
        for name in plan
    )

    return {
        "engine": "relay_tool_orchestrator_v1",
        "organization_id": str(organization_id),
        "focus": focus,
        "provider": provider,
        "mode": "read_only",
        "planning_mode": "bounded_deterministic",
        "automatic_remediation": False,
        "planned_tools": list(plan),
        "executed_tools": len(trace),
        "ready_tools": ready_tools,
        "tool_trace": trace,
        "investigation": report,
        "reasoning": reasoning,
    }
