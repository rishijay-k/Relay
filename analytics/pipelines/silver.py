from dataclasses import dataclass

from psycopg_pool import AsyncConnectionPool


@dataclass(frozen=True)
class PipelineResult:
    providers_inserted: int
    models_inserted: int
    facts_inserted: int


class SilverPipeline:

    def __init__(
        self,
        pool: AsyncConnectionPool,
    ):
        self.pool = pool

    async def run(self) -> PipelineResult:

        async with self.pool.connection() as conn, conn.transaction():

            await conn.execute(
                """
                    SELECT pg_advisory_xact_lock(801011)
                    """
            )

            providers = await conn.execute(
                """
                    INSERT INTO silver.dim_provider (
                        provider_name,
                        provider_type
                    )
                    SELECT DISTINCT
                        provider,
                        CASE
                            WHEN provider LIKE 'mock-%'
                                THEN 'simulated'
                            WHEN provider LIKE 'ollama-%'
                                THEN 'local'
                            ELSE 'cloud'
                        END
                    FROM bronze.request_events
                    WHERE status_code BETWEEN 200 AND 299
                      AND provider IS NOT NULL
                      AND served_model IS NOT NULL
                    ON CONFLICT (provider_name)
                    DO NOTHING
                    """
            )

            models = await conn.execute(
                """
                    INSERT INTO silver.dim_model (
                        model_name,
                        provider_id,
                        is_simulated
                    )
                    SELECT DISTINCT
                        b.served_model,
                        p.provider_id,
                        b.is_simulated
                    FROM bronze.request_events b
                    JOIN silver.dim_provider p
                        ON p.provider_name = b.provider
                    WHERE b.status_code BETWEEN 200 AND 299
                      AND b.served_model IS NOT NULL
                    ON CONFLICT (
                        provider_id,
                        model_name
                    )
                    DO NOTHING
                    """
            )

            facts = await conn.execute(
                """
                    INSERT INTO silver.fact_inference (
                        request_id,
                        provider_id,
                        model_id,
                        prompt_tokens,
                        completion_tokens,
                        latency_ms,
                        status_code,
                        fallback_used,
                        is_simulated,
                        event_time
                    )
                    SELECT
                        b.request_id,
                        p.provider_id,
                        m.model_id,
                        b.prompt_tokens,
                        b.completion_tokens,
                        b.latency_ms,
                        b.status_code,
                        b.fallback_used,
                        b.is_simulated,
                        b.event_time
                    FROM bronze.request_events b

                    JOIN silver.dim_provider p
                        ON p.provider_name = b.provider

                    JOIN silver.dim_model m
                        ON m.provider_id = p.provider_id
                        AND m.model_name = b.served_model

                    WHERE b.status_code BETWEEN 200 AND 299

                      AND NOT EXISTS (
                          SELECT 1
                          FROM silver.fact_inference f
                          WHERE f.request_id = b.request_id
                      )

                    ON CONFLICT (request_id)
                    DO NOTHING
                    """
            )

            return PipelineResult(
                providers_inserted=providers.rowcount,
                models_inserted=models.rowcount,
                facts_inserted=facts.rowcount,
            )
