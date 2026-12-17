import os
from uuid import uuid4

import pytest

from database.pool import create_database_pool
from governance.ledger_audit import audit_token_ledger
from governance.reservation_recovery import (
    list_stale_reservations,
    recover_reservation,
)
from governance.token_budget import TokenBudgetService


@pytest.mark.skipif(
    os.getenv("RELAY_INTEGRATION_TESTS") != "1",
    reason="Requires PostgreSQL integration environment",
)
@pytest.mark.asyncio
async def test_safe_reservation_recovery():

    pool = create_database_pool()
    org = uuid4()

    await pool.open(wait=True, timeout=10)

    try:

        async with pool.connection() as conn:

            await conn.execute("""
                INSERT INTO security.organizations (
                    organization_id, name
                )
                VALUES (%s, %s)
            """, (org, f"recovery-test-{org}"))

            await conn.execute("""
                INSERT INTO security.organization_policies (
                    organization_id,
                    daily_token_budget
                )
                VALUES (%s, 100)
            """, (org,))

        service = TokenBudgetService(pool)

        reservation = await service.reserve(org, 60)

        assert reservation is not None

        with pytest.raises(
            ValueError,
            match="not old enough",
        ):
            await recover_reservation(
                pool,
                reservation,
                20,
                "test-operator",
                "test-evidence-001",
            )

        print("PASS: Recent reservation protected")

        async with pool.connection() as conn:

            await conn.execute("""
                UPDATE security.token_reservations
                SET created_at =
                    NOW() - INTERVAL '20 minutes'
                WHERE reservation_id = %s
            """, (reservation,))

        stale = await list_stale_reservations(pool)

        assert any(
            row["reservation_id"] == str(reservation)
            for row in stale
        )

        print("PASS: Stale reservation identified")

        assert await recover_reservation(
            pool,
            reservation,
            20,
            "test-operator",
            "test-evidence-001",
        )

        print("PASS: Controlled recovery executed")

        assert not await recover_reservation(
            pool,
            reservation,
            20,
            "test-operator",
            "test-evidence-001",
        )

        print("PASS: Duplicate recovery prevented")

        with pytest.raises(
            ValueError,
            match="already settled",
        ):
            await recover_reservation(
                pool,
                reservation,
                30,
                "test-operator",
                "test-evidence-002",
            )

        print("PASS: Conflicting settlement rejected")

        report = await audit_token_ledger(pool, org)

        assert report["reserved_tokens"] == 0
        assert report["consumed_tokens"] == 20
        assert report["pending_reservations"] == 0
        assert report["mismatch_count"] == 0

        print("PASS: Recovered ledger reconciled")

        async with pool.connection() as conn:

            cursor = await conn.execute("""
                SELECT
                    actual_tokens,
                    operator_name,
                    evidence_reference
                FROM security.reservation_recoveries
                WHERE reservation_id = %s
            """, (reservation,))

            assert await cursor.fetchone() == (
                20,
                "test-operator",
                "test-evidence-001",
            )

        print("PASS: Recovery audit record verified")

    finally:

        try:

            async with pool.connection() as conn:

                await conn.execute("""
                    DELETE FROM security.reservation_recoveries
                    WHERE reservation_id IN (
                        SELECT reservation_id
                        FROM security.token_reservations
                        WHERE organization_id = %s
                    )
                """, (org,))

                await conn.execute("""
                    DELETE FROM security.token_reservations
                    WHERE organization_id = %s
                """, (org,))

                await conn.execute("""
                    DELETE FROM security.daily_token_usage
                    WHERE organization_id = %s
                """, (org,))

                await conn.execute("""
                    DELETE FROM security.organization_policies
                    WHERE organization_id = %s
                """, (org,))

                await conn.execute("""
                    DELETE FROM security.organizations
                    WHERE organization_id = %s
                """, (org,))

            print("PASS: Temporary test records removed")

        finally:
            await pool.close()
