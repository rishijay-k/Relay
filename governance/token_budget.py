from uuid import UUID, uuid4

from psycopg_pool import AsyncConnectionPool


class TokenBudgetService:

    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def reserve(
        self,
        organization_id: UUID,
        requested_tokens: int,
    ) -> UUID | None:

        if requested_tokens <= 0:
            raise ValueError(
                "Requested tokens must be positive"
            )

        reservation_id = uuid4()

        async with self.pool.connection() as conn, conn.transaction():

            cursor = await conn.execute("""
                    SELECT
                        p.daily_token_budget,
                        (CURRENT_TIMESTAMP
                         AT TIME ZONE 'UTC')::date
                    FROM security.organization_policies p
                    JOIN security.organizations o
                        USING (organization_id)
                    WHERE p.organization_id = %s
                      AND o.is_active = TRUE
                    FOR SHARE OF p, o
                """, (organization_id,))

            policy = await cursor.fetchone()

            if policy is None:
                raise ValueError(
                    "Active organization policy missing"
                )

            budget, usage_date = policy

            await conn.execute("""
                    INSERT INTO security.daily_token_usage (
                        organization_id,
                        usage_date
                    )
                    VALUES (%s, %s)
                    ON CONFLICT DO NOTHING
                """, (
                organization_id,
                usage_date,
            ))

            cursor = await conn.execute("""
                    UPDATE security.daily_token_usage
                    SET reserved_tokens =
                        reserved_tokens + %s,
                        updated_at = NOW()
                    WHERE organization_id = %s
                      AND usage_date = %s
                      AND consumed_tokens
                        + reserved_tokens + %s <= %s
                    RETURNING reserved_tokens
                """, (
                requested_tokens,
                organization_id,
                usage_date,
                requested_tokens,
                budget,
            ))

            if await cursor.fetchone() is None:
                return None

            await conn.execute("""
                    INSERT INTO security.token_reservations (
                        reservation_id,
                        organization_id,
                        usage_date,
                        reserved_tokens
                    )
                    VALUES (%s, %s, %s, %s)
                """, (
                reservation_id,
                organization_id,
                usage_date,
                requested_tokens,
            ))

        return reservation_id

    async def settle(
        self,
        reservation_id: UUID,
        actual_tokens: int,
    ) -> bool:

        if actual_tokens < 0:
            raise ValueError(
                "Actual tokens cannot be negative"
            )

        async with self.pool.connection() as conn, conn.transaction():

            cursor = await conn.execute("""
                    SELECT
                        organization_id,
                        usage_date,
                        reserved_tokens,
                        actual_tokens
                    FROM security.token_reservations
                    WHERE reservation_id = %s
                    FOR UPDATE
                """, (reservation_id,))

            row = await cursor.fetchone()

            if row is None:
                raise ValueError(
                    "Unknown token reservation"
                )

            org_id, day, reserved, settled = row

            if settled is not None:

                if settled != actual_tokens:
                    raise ValueError(
                        "Conflicting settlement"
                    )

                return False

            await conn.execute("""
                    UPDATE security.daily_token_usage
                    SET reserved_tokens =
                        reserved_tokens - %s,
                        consumed_tokens =
                        consumed_tokens + %s,
                        updated_at = NOW()
                    WHERE organization_id = %s
                      AND usage_date = %s
                """, (
                reserved,
                actual_tokens,
                org_id,
                day,
            ))

            await conn.execute("""
                    UPDATE security.token_reservations
                    SET actual_tokens = %s,
                        settled_at = NOW()
                    WHERE reservation_id = %s
                """, (
                actual_tokens,
                reservation_id,
            ))

        return True
