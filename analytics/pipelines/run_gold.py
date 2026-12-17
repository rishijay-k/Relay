import asyncio
import time

from analytics.pipelines.gold import GoldPipeline
from database.pool import create_database_pool


async def main():

    pool = create_database_pool()

    try:

        await pool.open(wait=True, timeout=10)

        started = time.perf_counter()

        result = await GoldPipeline(pool).run()

        elapsed = time.perf_counter() - started

        print("=== GOLD PIPELINE RESULTS ===")

        print("Hourly rows:", result.hourly_rows)
        print("Daily rows:", result.daily_rows)

        print(
            "Performance rows:",
            result.performance_rows,
        )

        print(f"Execution time: {elapsed:.4f}s")

        print("PASS: Gold pipeline completed")

    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
