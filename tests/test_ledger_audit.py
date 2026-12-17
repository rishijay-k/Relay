import os
from uuid import uuid4

import pytest

from database.pool import create_database_pool
from governance.ledger_audit import audit_token_ledger
from governance.token_budget import TokenBudgetService


@pytest.mark.skipif(
    os.getenv("RELAY_INTEGRATION_TESTS") != "1",
    reason="Requires PostgreSQL integration environment",
)
@pytest.mark.asyncio
async def test_ledger_audit():

    pool = create_database_pool()
    org_id = uuid4()

    await pool.open(wait=True, timeout=10)

    try:

        async with pool.connection() as conn:

            await conn.execute("""
                INSERT INTO security.organizations (
                    organization_id, name
                )
                VALUES (%s, %s)
            """, (
                org_id,
                f"ledger-audit-{org_id}",
            ))

            await conn.execute("""
                INSERT INTO security.organization_policies (
                    organization_id,
                    daily_token_budget
                )
                VALUES (%s, 100)
            """, (org_id,))

        service = TokenBudgetService(pool)

        pending = await service.reserve(org_id, 40)
        settled = await service.reserve(org_id, 20)

        assert pending is not None
        assert settled is not None

        await service.settle(settled, 12)

        report = await audit_token_ledger(
            pool, org_id
        )

        assert report["integrity"] == "verified"
        assert report["reserved_tokens"] == 40
        assert report["consumed_tokens"] == 12
        assert report["pending_reservations"] == 1

        print("PASS: Reserved and consumed tokens reconciled")

        async with pool.connection() as conn:

            await conn.execute("""
                UPDATE security.token_reservations
                SET created_at =
                    NOW() - INTERVAL '20 minutes'
                WHERE reservation_id = %s
            """, (pending,))

        report = await audit_token_ledger(
            pool, org_id
        )

        assert report["stale_pending_reservations"] == 1
        assert report["reserved_tokens"] == 40
        assert report["automatic_refunds"] is False

        print("PASS: Stale reservation detected safely")

        async with pool.connection() as conn:

            await conn.execute("""
                UPDATE security.daily_token_usage
                SET reserved_tokens = reserved_tokens + 1
                WHERE organization_id = %s
                  AND reserved_tokens = 40
            """, (org_id,))

        report = await audit_token_ledger(
            pool, org_id
        )

        assert report["integrity"] == "failed"
        assert report["mismatch_count"] == 1

        print("PASS: Accounting inconsistency detected")

    finally:

        try:

            async with pool.connection() as conn:

                await conn.execute("""
                    DELETE FROM security.token_reservations
                    WHERE organization_id = %s
                """, (org_id,))

                await conn.execute("""
                    DELETE FROM security.daily_token_usage
                    WHERE organization_id = %s
                """, (org_id,))

                await conn.execute("""
                    DELETE FROM security.organization_policies
                    WHERE organization_id = %s
                """, (org_id,))

                await conn.execute("""
                    DELETE FROM security.organizations
                    WHERE organization_id = %s
                """, (org_id,))

            print("PASS: Temporary test records removed")

        finally:
            await pool.close()
