from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean


@dataclass(frozen=True)
class DailyUsage:
    day: date
    tokens: int


def forecast_daily_usage(
    history: list[DailyUsage],
    horizon: int = 7,
) -> dict:

    if not 1 <= horizon <= 30:
        raise ValueError(
            "Forecast horizon must be 1 to 30 days"
        )

    for index, observation in enumerate(history):

        if observation.tokens < 0:
            raise ValueError(
                "Token usage cannot be negative"
            )

        if index > 0:
            expected = (
                history[index - 1].day
                + timedelta(days=1)
            )

            if observation.day != expected:
                raise ValueError(
                    "History must contain consecutive days"
                )

    active_days = sum(
        observation.tokens > 0
        for observation in history
    )

    result = {
        "model": "rolling_mean_7d",
        "history_days": len(history),
        "active_days": active_days,
        "horizon_days": horizon,
        "forecast": [],
        "backtest_mae_tokens": None,
    }

    if len(history) < 14 or active_days < 3:

        return {
            **result,
            "status": "insufficient_data",
            "reason": (
                "Requires at least 14 completed days "
                "and 3 active usage days"
            ),
        }

    values = [
        observation.tokens
        for observation in history
    ]

    errors = []

    for index in range(
        len(values) - 7,
        len(values),
    ):

        predicted = mean(
            values[index - 7:index]
        )

        errors.append(
            abs(values[index] - predicted)
        )

    expected_daily = mean(values[-7:])

    forecast = [
        {
            "date": (
                history[-1].day
                + timedelta(days=offset)
            ).isoformat(),
            "predicted_tokens": round(
                expected_daily, 2
            ),
        }
        for offset in range(1, horizon + 1)
    ]

    return {
        **result,
        "status": "ready",
        "forecast": forecast,
        "expected_daily_tokens": round(
            expected_daily, 2
        ),
        "expected_total_tokens": round(
            expected_daily * horizon, 2
        ),
        "backtest_mae_tokens": round(
            mean(errors), 2
        ),
    }
