from dataclasses import dataclass

from psycopg_pool import AsyncConnectionPool


@dataclass(frozen=True)
class GoldPipelineResult:
    hourly_rows: int
    daily_rows: int
    performance_rows: int


class GoldPipeline:

    def __init__(
        self,
        pool: AsyncConnectionPool,
    ):
        self.pool = pool

    async def run(self) -> GoldPipelineResult:

        async with self.pool.connection() as conn, conn.transaction():

            await conn.execute(
                "SELECT pg_advisory_xact_lock(801011)"
            )

            await conn.execute(
                "SET LOCAL TIME ZONE 'UTC'"
            )

            hourly = await conn.execute("""
                    INSERT INTO gold.hourly_usage (
                        bucket_start,
                        provider_id,
                        model_id,
                        is_simulated,
                        request_count,
                        prompt_tokens,
                        completion_tokens,
                        fallback_count
                    )
                    SELECT
                        date_trunc('hour', event_time),
                        provider_id,
                        model_id,
                        is_simulated,
                        COUNT(*),
                        SUM(prompt_tokens),
                        SUM(completion_tokens),
                        COUNT(*) FILTER (
                            WHERE fallback_used
                        )
                    FROM silver.fact_inference
                    GROUP BY 1, 2, 3, 4

                    ON CONFLICT (
                        bucket_start,
                        provider_id,
                        model_id,
                        is_simulated
                    )
                    DO UPDATE SET
                        request_count =
                            EXCLUDED.request_count,
                        prompt_tokens =
                            EXCLUDED.prompt_tokens,
                        completion_tokens =
                            EXCLUDED.completion_tokens,
                        fallback_count =
                            EXCLUDED.fallback_count,
                        refreshed_at = NOW()
                """)

            daily = await conn.execute("""
                    INSERT INTO gold.daily_usage (
                        usage_date,
                        is_simulated,
                        request_count,
                        prompt_tokens,
                        completion_tokens
                    )
                    SELECT
                        event_time::date,
                        is_simulated,
                        COUNT(*),
                        SUM(prompt_tokens),
                        SUM(completion_tokens)
                    FROM silver.fact_inference
                    GROUP BY 1, 2

                    ON CONFLICT (
                        usage_date,
                        is_simulated
                    )
                    DO UPDATE SET
                        request_count =
                            EXCLUDED.request_count,
                        prompt_tokens =
                            EXCLUDED.prompt_tokens,
                        completion_tokens =
                            EXCLUDED.completion_tokens,
                        refreshed_at = NOW()
                """)

            performance = await conn.execute("""
                    INSERT INTO gold.provider_performance (
                        usage_date,
                        provider_id,
                        is_simulated,
                        request_count,
                        avg_latency_ms,
                        p50_latency_ms,
                        p95_latency_ms,
                        p99_latency_ms,
                        max_latency_ms,
                        fallback_count
                    )
                    SELECT
                        event_time::date,
                        provider_id,
                        is_simulated,
                        COUNT(*),
                        AVG(latency_ms),
                        percentile_cont(0.50)
                            WITHIN GROUP (
                                ORDER BY latency_ms
                            ),
                        percentile_cont(0.95)
                            WITHIN GROUP (
                                ORDER BY latency_ms
                            ),
                        percentile_cont(0.99)
                            WITHIN GROUP (
                                ORDER BY latency_ms
                            ),
                        MAX(latency_ms),
                        COUNT(*) FILTER (
                            WHERE fallback_used
                        )
                    FROM silver.fact_inference
                    GROUP BY 1, 2, 3

                    ON CONFLICT (
                        usage_date,
                        provider_id,
                        is_simulated
                    )
                    DO UPDATE SET
                        request_count =
                            EXCLUDED.request_count,
                        avg_latency_ms =
                            EXCLUDED.avg_latency_ms,
                        p50_latency_ms =
                            EXCLUDED.p50_latency_ms,
                        p95_latency_ms =
                            EXCLUDED.p95_latency_ms,
                        p99_latency_ms =
                            EXCLUDED.p99_latency_ms,
                        max_latency_ms =
                            EXCLUDED.max_latency_ms,
                        fallback_count =
                            EXCLUDED.fallback_count,
                        refreshed_at = NOW()
                """)

            return GoldPipelineResult(
                hourly_rows=hourly.rowcount,
                daily_rows=daily.rowcount,
                performance_rows=performance.rowcount,
            )
