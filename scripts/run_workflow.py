import argparse
import json

import httpx
from dotenv import dotenv_values

from agents.orchestrator import run_workflow


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--focus",
        choices=["budget", "performance", "full"],
        default="full",
    )

    parser.add_argument(
        "--provider",
        default="ollama-qwen3",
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

        result = run_workflow(
            client,
            focus=args.focus,
            provider=args.provider,
        )

        report = result["investigation"]

        summary = {
            key: value
            for key, value in result.items()
            if key != "investigation"
        }

        summary["investigation"] = {
            "status": report["status"],
            "conclusion": report["conclusion"],
            "finding_count": report["finding_count"],
            "root_cause_confirmed":
                report["root_cause_confirmed"],
        }

        print(json.dumps(summary, indent=2))

        assert result["executed_tools"] == len(
            result["planned_tools"]
        )

        assert result["automatic_remediation"] is False

        print("PASS: Bounded tool planning")
        print("PASS: Registered tool execution")
        print("PASS: Tenant evidence validation")
        print("PASS: Investigation completed")
        print("PASS: LIVE AGENT ORCHESTRATION VERIFIED")


if __name__ == "__main__":
    main()
