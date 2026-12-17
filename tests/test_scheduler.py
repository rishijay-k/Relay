import asyncio

import pytest

from analytics.pipelines.quality import DataQualityError
from analytics.pipelines.scheduler import schedule


@pytest.mark.asyncio
async def test_scheduler_executes_multiple_runs():

    calls = []

    async def runner():
        calls.append("executed")

    runs = await schedule(
        interval=0.01,
        stop_event=asyncio.Event(),
        runner=runner,
        max_runs=3,
    )

    assert runs == 3
    assert len(calls) == 3


@pytest.mark.asyncio
async def test_scheduler_graceful_shutdown():

    stop_event = asyncio.Event()

    async def runner():
        stop_event.set()

    runs = await schedule(
        interval=60,
        stop_event=stop_event,
        runner=runner,
    )

    assert runs == 1


@pytest.mark.asyncio
async def test_scheduler_recovers_from_quality_failure():

    calls = []

    async def runner():

        calls.append("executed")

        if len(calls) == 1:
            raise DataQualityError(
                "Simulated quality failure"
            )

    runs = await schedule(
        interval=0.01,
        stop_event=asyncio.Event(),
        runner=runner,
        max_runs=2,
    )

    assert runs == 2
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_scheduler_rejects_invalid_interval():

    with pytest.raises(ValueError):

        await schedule(
            interval=0,
            stop_event=asyncio.Event(),
            max_runs=1,
        )


@pytest.mark.asyncio
async def test_scheduler_rejects_invalid_run_count():

    with pytest.raises(ValueError):

        await schedule(
            interval=1,
            stop_event=asyncio.Event(),
            max_runs=0,
        )


@pytest.mark.asyncio
async def test_scheduler_respects_preexisting_stop():

    stop_event = asyncio.Event()
    stop_event.set()

    async def runner():
        raise AssertionError(
            "Scheduler should not execute"
        )

    runs = await schedule(
        interval=1,
        stop_event=stop_event,
        runner=runner,
    )

    assert runs == 0
