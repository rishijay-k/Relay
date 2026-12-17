from uuid import UUID

from psycopg_pool import AsyncConnectionPool


class TenantUsageService:

    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def daily_usage(
        self,
        organization_id: UUID,
        days: int,
    ) -> list[dict]:

        async with self.pool.connection() as conn:

            cursor = await conn.execute("""
                WITH bounds AS (
                    SELECT (
                        CURRENT_TIMESTAMP
                        AT TIME ZONE 'UTC'
                    )::date AS today
                )
                SELECT
                    (event_time AT TIME ZONE 'UTC')::date,
                    is_simulated,
                    COUNT(*),
                    SUM(prompt_tokens),
                    SUM(completion_tokens),
                    SUM(total_tokens)
                FROM bronze.request_events
                CROSS JOIN bounds
                WHERE organization_id = %s
                  AND status_code BETWEEN 200 AND 299
                  AND event_time >= (
                      (today - (%s::integer - 1))::timestamp
                      AT TIME ZONE 'UTC'
                  )
                  AND event_time < (
                      (today + 1)::timestamp
                      AT TIME ZONE 'UTC'
                  )
                GROUP BY 1, 2
                ORDER BY 1, 2
            """, (organization_id, days))

            rows = await cursor.fetchall()

        return [
            {
                "date": row[0].isoformat(),
                "is_simulated": row[1],
                "requests": int(row[2]),
                "prompt_tokens": int(row[3]),
                "completion_tokens": int(row[4]),
                "total_tokens": int(row[5]),
            }
            for row in rows
        ]
