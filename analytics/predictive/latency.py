from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite
from statistics import mean


@dataclass(frozen=True)
class DailyLatency:
    day: date
    request_count: int
    p95_ms: float


def forecast_latency(
    history: list[DailyLatency],
    as_of: date,
    horizon: int = 7,
    slo_ms: float = 3000,
) -> dict:

    if not 1 <= horizon <= 30:
        raise ValueError("Invalid forecast horizon")

    if not isfinite(slo_ms) or slo_ms <= 0:
        raise ValueError("Invalid latency SLO")

    observations = {}

    for item in history:

        if (
            item.day in observations
            or item.request_count <= 0
            or not isfinite(item.p95_ms)
            or item.p95_ms < 0
            or item.day >= as_of
        ):
            raise ValueError("Invalid latency observation")

        observations[item.day] = item

    required_days = [
        as_of - timedelta(days=offset)
        for offset in range(14, 0, -1)
    ]

    qualified = [
        observations[day]
        for day in required_days
        if day in observations
        and observations[day].request_count >= 5
    ]

    result = {
        "model": "rolling_mean_daily_p95_7d",
        "metric": "daily_p95_latency_ms",
        "history_days": len(history),
        "qualified_days": len(qualified),
        "required_days": 14,
        "minimum_daily_requests": 5,
        "horizon_days": horizon,
        "slo_ms": slo_ms,
        "forecast": [],
        "backtest_mae_ms": None,
        "expected_daily_p95_ms": None,
        "slo_risk": "unknown",
    }

    if len(qualified) < 14:

        return {
            **result,
            "status": "insufficient_data",
            "reason": (
                "Requires 14 consecutive completed days "
                "with at least 5 requests per day"
            ),
        }

    values = [
        item.p95_ms for item in qualified
    ]

    expected = mean(values[-7:])

    errors = [
        abs(
            values[index]
            - mean(values[index - 7:index])
        )
        for index in range(7, 14)
    ]

    if expected >= slo_ms:
        risk = "at_or_above_slo"

    elif expected >= slo_ms * 0.8:
        risk = "near_slo"

    else:
        risk = "below_slo"

    return {
        **result,
        "status": "ready",
        "expected_daily_p95_ms": round(expected, 2),
        "backtest_mae_ms": round(mean(errors), 2),
        "slo_risk": risk,
        "forecast": [
            {
                "date": (
                    as_of + timedelta(days=offset)
                ).isoformat(),
                "predicted_p95_ms": round(expected, 2),
            }
            for offset in range(horizon)
        ],
    }
