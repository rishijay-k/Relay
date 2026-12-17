import argparse
import json

import httpx
from dotenv import dotenv_values

from agents.investigation import build_investigation
from agents.reasoning import prioritize_findings


def demo_report():

    return build_investigation(
        forecast={
            "status": "ready",
        },
        anomaly={
            "status": "ready",
            "classification": "high_usage",
            "observed_tokens": 180,
            "baseline_tokens": 100,
        },
        latency={
            "status": "insufficient_data",
        },
        budget_risk={
            "risk": "near_budget",
            "daily_budget": 1000,
            "projected_utilization_percent": 90,
        },
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use explicitly synthetic investigation evidence",
    )

    args = parser.parse_args()

    api_key = dotenv_values(
        ".env.relay-dev"
    )["RELAY_DEV_API_KEY"]

    with httpx.Client(
        base_url="http://127.0.0.1:8010",
        timeout=30,
        trust_env=False,
        headers={
            "Authorization": f"Bearer {api_key}",
        },
    ) as client:

        health = client.get("/health")
        health.raise_for_status()

        if args.demo:

            report = demo_report()
            source = "synthetic_demo"

        else:

            response = client.get(
                "/v1/analytics/investigation",
                params={
                    "provider": "ollama-qwen3",
                },
            )

            response.raise_for_status()

            report = response.json()
            source = "live_tenant_evidence"

        reasoning = prioritize_findings(
            report,
            client,
        )

        print(json.dumps({
            "evidence_source": source,
            "investigation": {
                "status": report["status"],
                "conclusion": report["conclusion"],
                "finding_count": report["finding_count"],
            },
            "reasoning": reasoning,
        }, indent=2))

        if args.demo:

            assert reasoning["status"] == "model_prioritized", (
                "Model prioritization not verified; "
                "deterministic fallback retained"
            )

            assert reasoning["model_output_validated"]
            assert reasoning["inference_request_id"]
            assert reasoning["reservation_id"]

            print("PASS: Local model inference")
            print("PASS: Gateway-governed reasoning")
            print("PASS: Model output validation")
            print("PASS: Reservation and telemetry headers")
            print("PASS: LIVE AGENT REASONING VERIFIED")

        else:

            print("PASS: Live investigation processed")


if __name__ == "__main__":
    main()
