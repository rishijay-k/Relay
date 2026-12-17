import asyncio
import time

from analytics.pipelines.silver import SilverPipeline
from database.pool import create_database_pool


async def main():

    pool = create_database_pool()

    try:
        await pool.open(wait=True, timeout=10)

        pipeline = SilverPipeline(pool)

        started = time.perf_counter()

        result = await pipeline.run()

        elapsed = time.perf_counter() - started

        print("=== SILVER ETL RESULTS ===")

        print(
            "Providers inserted:",
            result.providers_inserted,
        )

        print(
            "Models inserted:",
            result.models_inserted,
        )

        print(
            "Facts inserted:",
            result.facts_inserted,
        )

        print(f"Execution time: {elapsed:.4f}s")

        print("PASS: Silver ETL completed")

    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
