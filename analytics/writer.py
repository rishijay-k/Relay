from psycopg_pool import AsyncConnectionPool

from analytics.events import RequestEvent


class EventWriter:

    def __init__(
        self,
        pool: AsyncConnectionPool,
    ):
        self.pool = pool

    async def write(
        self,
        event: RequestEvent,
    ) -> bool:

        async with self.pool.connection() as conn, conn.transaction():

            cursor = await conn.execute(
                """
                    INSERT INTO bronze.request_events (
                        request_id,
                        organization_id,
                        requested_model,
                        served_model,
                        provider,
                        status_code,
                        prompt_tokens,
                        completion_tokens,
                        latency_ms,
                        fallback_used,
                        is_simulated,
                        event_time
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT (request_id)
                    DO NOTHING
                    RETURNING request_id
                    """,
                (
                        event.request_id,
                        event.organization_id,
                        event.requested_model,
                        event.served_model,
                        event.provider,
                        event.status_code,
                        event.prompt_tokens,
                        event.completion_tokens,
                        event.latency_ms,
                        event.fallback_used,
                        event.is_simulated,
                        event.event_time,
                    ),
            )

            inserted = await cursor.fetchone()

            if inserted is None:
                return False

            for attempt in event.attempts:

                await conn.execute(
                    """
                        INSERT INTO bronze.provider_attempts (
                            attempt_id,
                            request_id,
                            provider,
                            attempt_number,
                            status,
                            latency_ms,
                            error_type,
                            event_time
                        )
                        VALUES (
                            %s, %s, %s, %s,
                            %s, %s, %s, %s
                        )
                        """,
                    (
                        attempt.attempt_id,
                        event.request_id,
                        attempt.provider,
                        attempt.attempt_number,
                        attempt.status,
                        attempt.latency_ms,
                        attempt.error_type,
                        event.event_time,
                    ),
                )

            return True
