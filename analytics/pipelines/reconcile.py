import asyncio

from database.pool import create_database_pool


async def main():

    pool = create_database_pool()

    try:
        await pool.open(wait=True, timeout=10)

        async with pool.connection() as conn, conn.transaction():

            await conn.execute(
                """
                    SET TRANSACTION ISOLATION LEVEL
                    REPEATABLE READ
                    """
            )

            cursor = await conn.execute(
                """
                    SELECT
                        COUNT(*),
                        COALESCE(SUM(total_tokens), 0)
                    FROM bronze.request_events
                    WHERE status_code BETWEEN 200 AND 299
                      AND provider IS NOT NULL
                      AND served_model IS NOT NULL
                    """
            )

            bronze = await cursor.fetchone()

            cursor = await conn.execute(
                """
                    SELECT
                        COUNT(*),
                        COALESCE(SUM(total_tokens), 0)
                    FROM silver.fact_inference
                    """
            )

            silver = await cursor.fetchone()

            cursor = await conn.execute(
                """
                    SELECT COUNT(*)
                    FROM bronze.request_events b
                    LEFT JOIN silver.fact_inference f
                        ON f.request_id = b.request_id
                    WHERE b.status_code BETWEEN 200 AND 299
                      AND b.provider IS NOT NULL
                      AND b.served_model IS NOT NULL
                      AND (
                          f.request_id IS NULL
                          OR b.prompt_tokens
                              IS DISTINCT FROM f.prompt_tokens
                          OR b.completion_tokens
                              IS DISTINCT FROM f.completion_tokens
                          OR b.is_simulated
                              IS DISTINCT FROM f.is_simulated
                      )
                    """
            )

            mismatches = (
                await cursor.fetchone()
            )[0]

        print("=== DATA RECONCILIATION ===")

        print("Bronze requests:", bronze[0])
        print("Silver requests:", silver[0])

        print("Bronze tokens:", bronze[1])
        print("Silver tokens:", silver[1])

        print("Record mismatches:", mismatches)

        assert bronze[0] == silver[0]
        assert bronze[1] == silver[1]
        assert mismatches == 0

        print("PASS: Record count reconciliation")
        print("PASS: Token consumption reconciliation")
        print("PASS: Record-level data validation")
        print("PASS: Bronze-to-Silver consistency")

    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
