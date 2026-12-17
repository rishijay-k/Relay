import asyncio
import time
from uuid import uuid4

from psycopg import Error as PostgreSQLError
from psycopg_pool import PoolClosed, PoolTimeout

from analytics.pipelines.gold import GoldPipeline
from analytics.pipelines.quality import (
    DataQualityError,
    validate_analytics,
)
from analytics.pipelines.silver import SilverPipeline
from database.pool import create_database_pool


async def run_pipeline():

    pool = create_database_pool()

    run_id = uuid4()

    started = time.perf_counter()

    try:
        await pool.open(wait=True, timeout=10)

        async with pool.connection() as lock_conn:

            cursor = await lock_conn.execute(
                "SELECT pg_try_advisory_lock(801012)"
            )

            acquired = (await cursor.fetchone())[0]

            await lock_conn.commit()

            if not acquired:
                print("SKIP: Pipeline already running")
                return

            try:
                async with pool.connection() as conn:

                    await conn.execute("""
                        INSERT INTO ops.pipeline_runs (
                            run_id,
                            pipeline_name,
                            status
                        )
                        VALUES (
                            %s,
                            'relay_analytics',
                            'running'
                        )
                    """, (run_id,))

                try:

                    silver = await SilverPipeline(
                        pool
                    ).run()

                    gold = await GoldPipeline(
                        pool
                    ).run()

                    quality = await validate_analytics(
                        pool
                    )

                    duration = (
                        time.perf_counter() - started
                    ) * 1000

                    async with pool.connection() as conn:

                        await conn.execute("""
                            UPDATE ops.pipeline_runs
                            SET
                                status = 'success',
                                completed_at = NOW(),
                                duration_ms = %s,
                                facts_inserted = %s,
                                hourly_rows = %s,
                                daily_rows = %s,
                                performance_rows = %s
                            WHERE run_id = %s
                        """, (
                            duration,
                            silver.facts_inserted,
                            gold.hourly_rows,
                            gold.daily_rows,
                            gold.performance_rows,
                            run_id,
                        ))

                    print("=== RELAY PIPELINE RUN ===")
                    print("Run ID:", run_id)
                    print("Status: SUCCESS")
                    print(
                        "New facts:",
                        silver.facts_inserted,
                    )
                    print(
                        "Requests:",
                        quality["requests"],
                    )
                    print(
                        "Tokens:",
                        quality["tokens"],
                    )
                    print(
                        f"Duration: {duration:.2f} ms"
                    )
                    print("PASS: Data quality validation")
                    print("PASS: Pipeline execution")

                except (
                    PostgreSQLError,
                    PoolTimeout,
                    PoolClosed,
                    DataQualityError,
                ) as exc:

                    async with pool.connection() as conn:

                        await conn.execute("""
                            UPDATE ops.pipeline_runs
                            SET
                                status = 'failed',
                                completed_at = NOW(),
                                duration_ms = %s,
                                error_type = %s
                            WHERE run_id = %s
                        """, (
                            (
                                time.perf_counter()
                                - started
                            ) * 1000,
                            type(exc).__name__,
                            run_id,
                        ))

                    raise

            finally:

                await lock_conn.execute(
                    "SELECT pg_advisory_unlock(801012)"
                )

                await lock_conn.commit()

    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(run_pipeline())
