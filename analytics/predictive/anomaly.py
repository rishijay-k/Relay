from datetime import timedelta
from statistics import median

from analytics.predictive.forecast import DailyUsage


def detect_usage_anomaly(
    history: list[DailyUsage],
) -> dict:

    for index, observation in enumerate(history):

        if observation.tokens < 0:
            raise ValueError("Negative token usage")

        if index > 0:
            expected = (
                history[index - 1].day
                + timedelta(days=1)
            )

            if observation.day != expected:
                raise ValueError(
                    "History must contain consecutive days"
                )

    result = {
        "model": "median_absolute_deviation",
        "history_days": len(history),
        "baseline_days": 14,
        "status": "insufficient_data",
        "classification": "unknown",
        "observed_date": None,
        "observed_tokens": None,
        "baseline_tokens": None,
        "lower_threshold": None,
        "upper_threshold": None,
    }

    if len(history) < 15:
        return {
            **result,
            "reason": "Requires 15 completed days",
        }

    baseline = [
        item.tokens
        for item in history[-15:-1]
    ]

    active_days = sum(
        value > 0 for value in baseline
    )

    if active_days < 8:
        return {
            **result,
            "reason": "Requires 8 active baseline days",
        }

    observed = history[-1]
    center = median(baseline)

    mad = median([
        abs(value - center)
        for value in baseline
    ])

    margin = max(
        3 * 1.4826 * mad,
        center * 0.25,
        1.0,
    )

    lower = max(0, center - margin)
    upper = center + margin

    if observed.tokens > upper:
        classification = "high_usage"

    elif observed.tokens < lower:
        classification = "low_usage"

    else:
        classification = "normal"

    return {
        **result,
        "status": "ready",
        "classification": classification,
        "observed_date": observed.day.isoformat(),
        "observed_tokens": observed.tokens,
        "baseline_tokens": round(center, 2),
        "lower_threshold": round(lower, 2),
        "upper_threshold": round(upper, 2),
        "baseline_active_days": active_days,
    }
