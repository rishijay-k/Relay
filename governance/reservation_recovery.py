from uuid import UUID

from psycopg_pool import AsyncConnectionPool


async def recover_reservation(
    pool: AsyncConnectionPool,
    reservation_id: UUID,
    actual_tokens: int,
    operator: str,
    evidence_ref: str,
) -> bool:

    if actual_tokens < 0:
        raise ValueError("Negative token consumption")

    if not operator.strip() or len(operator) > 100:
        raise ValueError("Invalid operator identity")

    if not evidence_ref.strip() or len(evidence_ref) > 500:
        raise ValueError("Evidence reference required")

    async with pool.connection() as conn, conn.transaction():

        cursor = await conn.execute("""
                SELECT
                    organization_id,
                    usage_date,
                    reserved_tokens,
                    actual_tokens,
                    created_at <
                        NOW() - INTERVAL '15 minutes'
                FROM security.token_reservations
                WHERE reservation_id = %s
                FOR UPDATE
            """, (reservation_id,))

        row = await cursor.fetchone()

        if row is None:
            raise ValueError("Unknown reservation")

        org, day, reserved, settled, stale = row

        if settled is not None:

            cursor = await conn.execute("""
                    SELECT
                        actual_tokens,
                        operator_name,
                        evidence_reference
                    FROM security.reservation_recoveries
                    WHERE reservation_id = %s
                """, (reservation_id,))

            previous = await cursor.fetchone()

            if previous == (
                actual_tokens,
                operator,
                evidence_ref,
            ):
                return False

            raise ValueError(
                "Reservation already settled"
            )

        if not stale:
            raise ValueError(
                "Reservation is not old enough"
            )

        cursor = await conn.execute("""
                UPDATE security.daily_token_usage
                SET reserved_tokens =
                        reserved_tokens - %s,
                    consumed_tokens =
                        consumed_tokens + %s,
                    updated_at = NOW()
                WHERE organization_id = %s
                  AND usage_date = %s
                  AND reserved_tokens >= %s
            """, (
            reserved,
            actual_tokens,
            org,
            day,
            reserved,
        ))

        if cursor.rowcount != 1:
            raise RuntimeError(
                "Ledger inconsistency"
            )

        await conn.execute("""
                UPDATE security.token_reservations
                SET actual_tokens = %s,
                    settled_at = NOW()
                WHERE reservation_id = %s
            """, (
            actual_tokens,
            reservation_id,
        ))

        await conn.execute("""
                INSERT INTO security.reservation_recoveries (
                    reservation_id,
                    actual_tokens,
                    operator_name,
                    evidence_reference
                )
                VALUES (%s, %s, %s, %s)
            """, (
            reservation_id,
            actual_tokens,
            operator,
            evidence_ref,
        ))

    return True


async def list_stale_reservations(
    pool: AsyncConnectionPool,
) -> list[dict]:

    async with pool.connection() as conn:

        cursor = await conn.execute("""
            SELECT
                reservation_id,
                organization_id,
                usage_date,
                reserved_tokens,
                created_at
            FROM security.token_reservations
            WHERE settled_at IS NULL
              AND created_at <
                  NOW() - INTERVAL '15 minutes'
            ORDER BY created_at
        """)

        rows = await cursor.fetchall()

    return [
        {
            "reservation_id": str(row[0]),
            "organization_id": str(row[1]),
            "usage_date": row[2].isoformat(),
            "reserved_tokens": int(row[3]),
            "created_at": row[4].isoformat(),
        }
        for row in rows
    ]
