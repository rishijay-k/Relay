import argparse
import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable

from psycopg import Error as PostgreSQLError
from psycopg_pool import PoolClosed, PoolTimeout

from analytics.pipelines.orchestrator import run_pipeline
from analytics.pipelines.quality import DataQualityError

logger = logging.getLogger("relay.scheduler")


async def schedule(
    interval: float,
    stop_event: asyncio.Event,
    runner: Callable[[], Awaitable[None]] = run_pipeline,
    max_runs: int | None = None,
) -> int:

    if interval <= 0:
        raise ValueError("Interval must be positive")

    if max_runs is not None and max_runs < 1:
        raise ValueError("max_runs must be positive")

    runs = 0

    while not stop_event.is_set():

        logger.info(
            "Starting scheduled pipeline execution"
        )

        try:
            await runner()

        except (
            PostgreSQLError,
            PoolTimeout,
            PoolClosed,
            DataQualityError,
        ) as exc:

            logger.error(
                "Pipeline execution failed: %s",
                type(exc).__name__,
            )

        runs += 1

        if max_runs is not None and runs >= max_runs:
            break

        if stop_event.is_set():
            break

        try:
            await asyncio.wait_for(
                stop_event.wait(),
                timeout=interval,
            )

        except TimeoutError:
            continue

    logger.info(
        "Scheduler stopped after %s execution cycles",
        runs,
    )

    return runs


async def main(
    interval: float,
    max_runs: int | None,
):

    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(
            sig,
            stop_event.set,
        )

    try:
        await schedule(
            interval=interval,
            stop_event=stop_event,
            max_runs=max_runs,
        )

    finally:
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.remove_signal_handler(sig)


if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(message)s"
        ),
    )

    parser = argparse.ArgumentParser(
        description="Relay analytics scheduler"
    )

    parser.add_argument(
        "--interval",
        type=float,
        default=60,
    )

    parser.add_argument(
        "--max-runs",
        type=int,
        default=None,
    )

    args = parser.parse_args()

    asyncio.run(
        main(
            interval=args.interval,
            max_runs=args.max_runs,
        )
    )
