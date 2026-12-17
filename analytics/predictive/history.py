from datetime import date, timedelta
from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from analytics.predictive.forecast import DailyUsage
from analytics.predictive.latency import DailyLatency


class ForecastHistoryService:

    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def load(
        self,
        organization_id: UUID,
    ) -> list[DailyUsage]:

        async with self.pool.connection() as conn:

            cursor = await conn.execute("""
                WITH clock AS (
                    SELECT (
                        CURRENT_TIMESTAMP
                        AT TIME ZONE 'UTC'
                    )::date AS today
                ),
                first_seen AS (
                    SELECT (
                        MIN(event_time)
                        AT TIME ZONE 'UTC'
                    )::date AS first_day
                    FROM bronze.request_events
                    WHERE organization_id = %s
                      AND is_simulated = FALSE
                      AND status_code BETWEEN 200 AND 299
                ),
                bounds AS (
                    SELECT
                        today,
                        CASE
                            WHEN first_day IS NOT NULL
                            THEN GREATEST(
                                today - 90,
                                first_day + 1
                            )
                        END AS start_day
                    FROM clock
                    CROSS JOIN first_seen
                ),
                calendar AS (
                    SELECT
                        start_day + offset_day AS day
                    FROM bounds
                    CROSS JOIN LATERAL
                        generate_series(
                            0,
                            today - start_day - 1
                        ) AS s(offset_day)
                )
                SELECT
                    c.day,
                    COALESCE(
                        SUM(e.total_tokens), 0
                    ) AS tokens
                FROM calendar c
                LEFT JOIN bronze.request_events e
                    ON e.organization_id = %s
                    AND e.is_simulated = FALSE
                    AND e.status_code BETWEEN 200 AND 299
                    AND e.event_time >= (
                        c.day::timestamp
                        AT TIME ZONE 'UTC'
                    )
                    AND e.event_time < (
                        (c.day + 1)::timestamp
                        AT TIME ZONE 'UTC'
                    )
                GROUP BY c.day
                ORDER BY c.day
            """, (
                organization_id,
                organization_id,
            ))

            rows = await cursor.fetchall()

        return [
            DailyUsage(
                day=row[0],
                tokens=int(row[1]),
            )
            for row in rows
        ]


    async def load_latency(
        self,
        organization_id: UUID,
        provider: str,
        as_of: date,
    ) -> list[DailyLatency]:

        start_day = as_of - timedelta(days=14)

        async with self.pool.connection() as conn:

            cursor = await conn.execute("""
                SELECT
                    (event_time AT TIME ZONE 'UTC')::date,
                    COUNT(*),
                    percentile_cont(0.95)
                    WITHIN GROUP (ORDER BY latency_ms)
                FROM bronze.request_events
                WHERE organization_id = %s
                  AND provider = %s
                  AND is_simulated = FALSE
                  AND status_code BETWEEN 200 AND 299
                  AND event_time >= (
                      %s::date::timestamp
                      AT TIME ZONE 'UTC'
                  )
                  AND event_time < (
                      %s::date::timestamp
                      AT TIME ZONE 'UTC'
                  )
                GROUP BY 1
                ORDER BY 1
            """, (
                organization_id,
                provider,
                start_day,
                as_of,
            ))

            rows = await cursor.fetchall()

        return [
            DailyLatency(
                day=row[0],
                request_count=int(row[1]),
                p95_ms=float(row[2]),
            )
            for row in rows
        ]
