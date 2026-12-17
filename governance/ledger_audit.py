from uuid import UUID

from psycopg_pool import AsyncConnectionPool


async def audit_token_ledger(
    pool: AsyncConnectionPool,
    organization_id: UUID | None = None,
) -> dict:

    async with pool.connection() as conn:

        cursor = await conn.execute("""
            SELECT
                u.organization_id,
                u.usage_date,
                u.reserved_tokens,
                u.consumed_tokens,
                COALESCE(
                    SUM(r.reserved_tokens)
                    FILTER (WHERE r.settled_at IS NULL),
                    0
                ),
                COALESCE(SUM(r.actual_tokens), 0),
                COUNT(r.reservation_id)
                    FILTER (WHERE r.settled_at IS NULL),
                COUNT(r.reservation_id)
                    FILTER (
                        WHERE r.settled_at IS NULL
                        AND r.created_at <
                            NOW() - INTERVAL '15 minutes'
                    )
            FROM security.daily_token_usage u
            LEFT JOIN security.token_reservations r
                ON r.organization_id = u.organization_id
                AND r.usage_date = u.usage_date
            WHERE u.organization_id = COALESCE(
                %s::uuid, u.organization_id
            )
            GROUP BY
                u.organization_id,
                u.usage_date,
                u.reserved_tokens,
                u.consumed_tokens
            ORDER BY u.usage_date, u.organization_id
        """, (organization_id,))

        rows = await cursor.fetchall()

    mismatches = []

    for row in rows:

        if row[2:4] != row[4:6]:

            mismatches.append({
                "organization_id": str(row[0]),
                "usage_date": row[1].isoformat(),
                "ledger_reserved": int(row[2]),
                "ledger_consumed": int(row[3]),
                "expected_reserved": int(row[4]),
                "expected_consumed": int(row[5]),
            })

    return {
        "mode": "read_only",
        "ledger_rows": len(rows),
        "reserved_tokens": sum(
            int(row[2]) for row in rows
        ),
        "consumed_tokens": sum(
            int(row[3]) for row in rows
        ),
        "pending_reservations": sum(
            int(row[6]) for row in rows
        ),
        "stale_pending_reservations": sum(
            int(row[7]) for row in rows
        ),
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "integrity": (
            "failed" if mismatches else "verified"
        ),
        "automatic_refunds": False,
    }
