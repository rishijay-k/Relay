from psycopg_pool import AsyncConnectionPool


class DataQualityError(RuntimeError):
    pass


async def validate_analytics(
    pool: AsyncConnectionPool,
):

    async with pool.connection() as conn, conn.transaction():

        await conn.execute(
            "SET TRANSACTION ISOLATION LEVEL "
            "REPEATABLE READ"
        )

        cursor = await conn.execute("""
                SELECT
                    COUNT(*),
                    COALESCE(SUM(total_tokens), 0)
                FROM silver.fact_inference
            """)

        silver = await cursor.fetchone()

        cursor = await conn.execute("""
                SELECT
                    COALESCE(SUM(request_count), 0),
                    COALESCE(SUM(total_tokens), 0)
                FROM gold.hourly_usage
            """)

        hourly = await cursor.fetchone()

        cursor = await conn.execute("""
                SELECT
                    COALESCE(SUM(request_count), 0),
                    COALESCE(SUM(total_tokens), 0)
                FROM gold.daily_usage
            """)

        daily = await cursor.fetchone()

        cursor = await conn.execute("""
                SELECT
                    COALESCE(SUM(request_count), 0)
                FROM gold.provider_performance
            """)

        performance = await cursor.fetchone()

        if silver != hourly:
            raise DataQualityError(
                "Hourly reconciliation failed"
            )

        if silver != daily:
            raise DataQualityError(
                "Daily reconciliation failed"
            )

        if silver[0] != performance[0]:
            raise DataQualityError(
                "Provider reconciliation failed"
            )

        return {
            "requests": silver[0],
            "tokens": silver[1],
        }
