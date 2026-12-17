import asyncio
import json

from database.pool import create_database_pool
from governance.ledger_audit import audit_token_ledger


async def main():

    pool = create_database_pool()

    try:
        await pool.open(wait=True, timeout=10)

        report = await audit_token_ledger(pool)

        print(json.dumps(report, indent=2))

        if report["mismatch_count"]:
            raise SystemExit(
                "FAIL: Ledger reconciliation mismatch"
            )

        print("PASS: Token ledger integrity")

        if report["stale_pending_reservations"]:
            print(
                "WARNING: Old pending reservations "
                "require manual investigation"
            )
        else:
            print("PASS: No stale pending reservations")

        print("PASS: READ-ONLY LEDGER AUDIT COMPLETE")

    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
