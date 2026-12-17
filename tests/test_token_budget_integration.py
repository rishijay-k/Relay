import asyncio
import os
from uuid import uuid4

import pytest

from database.pool import create_database_pool
from governance.token_budget import TokenBudgetService

pytestmark = pytest.mark.skipif(
    os.getenv("RELAY_INTEGRATION_TESTS") != "1",
    reason="Requires local PostgreSQL",
)


@pytest.mark.asyncio
async def test_atomic_token_budget():

    pool = create_database_pool()
    await pool.open(wait=True, timeout=10)

    org_id = uuid4()

    try:

        async with pool.connection() as conn:

            await conn.execute("""
                INSERT INTO security.organizations (
                    organization_id, name
                )
                VALUES (%s, %s)
            """, (
                org_id,
                f"budget-test-{org_id}",
            ))

            await conn.execute("""
                INSERT INTO security.organization_policies (
                    organization_id,
                    daily_token_budget
                )
                VALUES (%s, 100)
            """, (org_id,))

        service = TokenBudgetService(pool)

        results = await asyncio.gather(*[
            service.reserve(org_id, 30)
            for _ in range(8)
        ])

        accepted = [
            result for result in results
            if result is not None
        ]

        assert len(accepted) == 3
        assert results.count(None) == 5

        print("PASS: Three reservations accepted")
        print("PASS: Five reservations rejected")

        async with pool.connection() as conn:

            cursor = await conn.execute("""
                SELECT reserved_tokens, consumed_tokens
                FROM security.daily_token_usage
                WHERE organization_id = %s
            """, (org_id,))

            assert await cursor.fetchone() == (90, 0)

        print("PASS: Atomic concurrency control")

        reservation = accepted[0]

        assert await service.settle(reservation, 20)

        assert not await service.settle(
            reservation, 20
        )

        print("PASS: Actual token settlement")
        print("PASS: Duplicate settlement prevented")

        with pytest.raises(ValueError):
            await service.settle(reservation, 25)

        print("PASS: Conflicting settlement rejected")

        async with pool.connection() as conn:

            cursor = await conn.execute("""
                SELECT reserved_tokens, consumed_tokens
                FROM security.daily_token_usage
                WHERE organization_id = %s
            """, (org_id,))

            assert await cursor.fetchone() == (60, 20)

        assert await service.reserve(
            org_id, 20
        ) is not None

        assert await service.reserve(
            org_id, 1
        ) is None

        print("PASS: Unused capacity recovered")
        print("PASS: Budget ceiling enforced")

        print("PASS: ATOMIC TOKEN BUDGET VERIFIED")

    finally:

        try:
            async with pool.connection() as conn:

                for table in (
                    "token_reservations",
                    "daily_token_usage",
                    "organization_policies",
                    "organizations",
                ):
                    await conn.execute(
                        f"DELETE FROM security.{table} "
                        "WHERE organization_id = %s",
                        (org_id,),
                    )

            print("PASS: Temporary test data removed")

        finally:
            await pool.close()
