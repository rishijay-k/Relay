from datetime import date, timedelta

import pytest

from analytics.predictive.forecast import (
    DailyUsage,
    forecast_daily_usage,
)


def make_history(values):

    start = date(2026, 1, 1)

    return [
        DailyUsage(
            day=start + timedelta(days=index),
            tokens=value,
        )
        for index, value in enumerate(values)
    ]


def test_insufficient_history():

    result = forecast_daily_usage(
        make_history([100] * 5)
    )

    assert result["status"] == "insufficient_data"
    assert result["forecast"] == []


def test_insufficient_activity():

    result = forecast_daily_usage(
        make_history([0] * 12 + [100, 100])
    )

    assert result["status"] == "insufficient_data"


def test_constant_usage_forecast():

    result = forecast_daily_usage(
        make_history([100] * 14)
    )

    assert result["status"] == "ready"
    assert len(result["forecast"]) == 7
    assert result["expected_daily_tokens"] == 100
    assert result["expected_total_tokens"] == 700
    assert result["backtest_mae_tokens"] == 0

    assert result["forecast"][0]["date"] == (
        "2026-01-15"
    )


def test_growing_usage_forecast():

    result = forecast_daily_usage(
        make_history(list(range(1, 15)))
    )

    assert result["expected_daily_tokens"] == 11
    assert result["expected_total_tokens"] == 77
    assert result["backtest_mae_tokens"] == 4


def test_missing_calendar_day_rejected():

    history = make_history([100] * 14)
    history.pop(5)

    with pytest.raises(ValueError):
        forecast_daily_usage(history)


def test_negative_token_usage_rejected():

    with pytest.raises(ValueError):
        forecast_daily_usage(
            make_history([-100] * 14)
        )


@pytest.mark.parametrize("horizon", [0, 31])
def test_invalid_forecast_horizon(horizon):

    with pytest.raises(ValueError):
        forecast_daily_usage(
            make_history([100] * 14),
            horizon=horizon,
        )
