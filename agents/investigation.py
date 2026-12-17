def build_investigation(
    forecast: dict,
    anomaly: dict,
    latency: dict,
    budget_risk: dict,
) -> dict:

    findings = []

    checks = {
        "consumption_forecast": forecast["status"],
        "usage_anomaly": anomaly["status"],
        "latency_forecast": latency["status"],
    }

    def add_finding(
        code,
        severity,
        summary,
        evidence,
        recommendation,
    ):
        findings.append({
            "code": code,
            "severity": severity,
            "summary": summary,
            "evidence": evidence,
            "recommendation": recommendation,
        })

    if forecast["status"] == "ready":

        risk = budget_risk["risk"]

        if risk in {
            "near_budget",
            "at_or_above_budget",
        }:

            add_finding(
                code="budget_risk",
                severity=(
                    "high"
                    if risk == "at_or_above_budget"
                    else "medium"
                ),
                summary="Projected token budget pressure",
                evidence={
                    "risk": risk,
                    "projected_utilization_percent":
                        budget_risk[
                            "projected_utilization_percent"
                        ],
                    "daily_budget":
                        budget_risk["daily_budget"],
                },
                recommendation=(
                    "Review workload demand and "
                    "organization token allocation."
                ),
            )

    if anomaly["status"] == "ready":

        classification = anomaly["classification"]

        if classification in {
            "high_usage",
            "low_usage",
        }:

            add_finding(
                code="usage_anomaly",
                severity="medium",
                summary="Unusual daily token consumption",
                evidence={
                    "classification": classification,
                    "observed_tokens":
                        anomaly["observed_tokens"],
                    "baseline_tokens":
                        anomaly["baseline_tokens"],
                },
                recommendation=(
                    "Inspect workload changes and "
                    "verify telemetry completeness."
                ),
            )

    if latency["status"] == "ready":

        risk = latency["slo_risk"]

        if risk in {
            "near_slo",
            "at_or_above_slo",
        }:

            add_finding(
                code="latency_risk",
                severity=(
                    "high"
                    if risk == "at_or_above_slo"
                    else "medium"
                ),
                summary="Projected inference latency risk",
                evidence={
                    "risk": risk,
                    "predicted_p95_ms":
                        latency["expected_daily_p95_ms"],
                    "slo_ms": latency["slo_ms"],
                },
                recommendation=(
                    "Review provider performance, "
                    "request sizes and infrastructure load."
                ),
            )

    completed = sum(
        status == "ready"
        for status in checks.values()
    )

    if completed == 0:
        status = "insufficient_data"

    elif completed < len(checks):
        status = "partial"

    else:
        status = "complete"

    if findings:
        conclusion = "attention_required"

    elif completed == 0:
        conclusion = "unknown"

    elif completed < len(checks):
        conclusion = "inconclusive"

    else:
        conclusion = "no_signals_detected"

    severity_order = {
        "high": 0,
        "medium": 1,
    }

    findings.sort(
        key=lambda item: severity_order[
            item["severity"]
        ]
    )

    return {
        "engine": "relay_evidence_investigator_v1",
        "mode": "read_only",
        "status": status,
        "conclusion": conclusion,
        "checks": checks,
        "completed_checks": completed,
        "total_checks": len(checks),
        "findings": findings,
        "finding_count": len(findings),
        "root_cause_confirmed": False,
        "automatic_remediation": False,
        "evidence": {
            "forecast": forecast,
            "anomaly": anomaly,
            "latency": latency,
            "budget_risk": budget_risk,
        },
    }
