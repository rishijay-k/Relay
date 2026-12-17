import argparse
import asyncio
import json
from uuid import UUID

from database.pool import create_database_pool
from governance.reservation_recovery import (
    list_stale_reservations,
    recover_reservation,
)


async def main():

    parser = argparse.ArgumentParser()

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    commands.add_parser("list")

    resolve = commands.add_parser("resolve")

    resolve.add_argument(
        "--reservation-id",
        type=UUID,
        required=True,
    )

    resolve.add_argument(
        "--actual-tokens",
        type=int,
        required=True,
    )

    resolve.add_argument(
        "--operator",
        required=True,
    )

    resolve.add_argument(
        "--evidence-ref",
        required=True,
    )

    resolve.add_argument(
        "--confirm-inactive",
        action="store_true",
        required=True,
    )

    resolve.add_argument(
        "--apply",
        action="store_true",
        required=True,
    )

    args = parser.parse_args()

    pool = create_database_pool()

    try:
        await pool.open(wait=True, timeout=10)

        if args.command == "list":

            rows = await list_stale_reservations(pool)

            print(json.dumps(rows, indent=2))
            print("Stale reservations:", len(rows))
            print("PASS: Read-only recovery inspection")

        else:

            changed = await recover_reservation(
                pool,
                args.reservation_id,
                args.actual_tokens,
                args.operator,
                args.evidence_ref,
            )

            print(
                "PASS: Reservation recovered"
                if changed
                else "PASS: Recovery already recorded"
            )

    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
