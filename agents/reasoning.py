import json

import httpx

MODEL = "ollama-qwen3"

SEVERITY_ORDER = {
    "high": 0,
    "medium": 1,
}


def prioritize_findings(
    report: dict,
    client: httpx.Client,
) -> dict:

    findings = sorted(
        report["findings"],
        key=lambda item: SEVERITY_ORDER[item["severity"]],
    )

    result = {
        "model": MODEL,
        "mode": "read_only",
        "status": "not_needed",
        "model_output_validated": False,
        "automatic_remediation": False,
        "ordered_findings": findings,
    }

    if len(findings) < 2:
        return {
            **result,
            "reason": "Fewer than two findings to prioritize",
        }

    codes = [item["code"] for item in findings]

    evidence = [
        {
            "code": item["code"],
            "severity": item["severity"],
            "summary": item["summary"],
            "evidence": item["evidence"],
        }
        for item in findings
    ]

    messages = [
        {
            "role": "system",
            "content": (
                "Prioritize operational findings. "
                "Return only a JSON object with the key "
                "priority_order containing an ordered list "
                "of all supplied finding codes. "
                "Include every code exactly once. "
                "High severity must precede medium severity. "
                "Do not invent findings or add explanations."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(evidence),
        },
    ]

    def fallback(reason):
        return {
            **result,
            "status": "fallback",
            "reason": reason,
        }

    try:
        response = client.post(
            "/v1/chat/completions",
            json={
                "model": MODEL,
                "messages": messages,
                "temperature": 0,
                "max_tokens": 128,
            },
            timeout=150,
        )

        response.raise_for_status()

    except httpx.HTTPStatusError as exc:
        return fallback(
            f"Gateway returned HTTP {exc.response.status_code}"
        )

    except httpx.RequestError:
        return fallback("Local inference unavailable")

    try:
        content = response.json()[
            "choices"
        ][0]["message"]["content"]

        if not isinstance(content, str):
            return fallback("Invalid model response")

        content = content.strip()

        if content.startswith("```json\n") and content.endswith("```"):
            content = content[8:-3].strip()

        parsed = json.loads(content)

        if not isinstance(parsed, dict):
            return fallback("Invalid response structure")

        if set(parsed) != {"priority_order"}:
            return fallback("Unexpected response fields")

        order = parsed["priority_order"]

        if (
            not isinstance(order, list)
            or not all(
                isinstance(code, str) for code in order
            )
            or len(order) != len(codes)
            or set(order) != set(codes)
        ):
            return fallback("Invalid finding codes")

        by_code = {
            item["code"]: item
            for item in findings
        }

        ordered = [
            by_code[code]
            for code in order
        ]

        severities = [
            SEVERITY_ORDER[item["severity"]]
            for item in ordered
        ]

        if severities != sorted(severities):
            return fallback("Severity ordering violation")

    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ):
        return fallback("Invalid model output")

    return {
        **result,
        "status": "model_prioritized",
        "model_output_validated": True,
        "ordered_findings": ordered,
        "inference_request_id": response.headers.get(
            "X-Relay-Request-ID"
        ),
        "reservation_id": response.headers.get(
            "X-Relay-Reservation-ID"
        ),
    }
