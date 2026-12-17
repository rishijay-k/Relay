import asyncio
import os
from pathlib import Path
from uuid import uuid4

from database.pool import create_database_pool
from security.keys import generate_api_key


async def main():

    path = Path(".env.relay-dev")

    if path.exists():
        print("STOP: Development key file already exists")
        return

    pool = create_database_pool()

    generated = generate_api_key()
    key_id = uuid4()

    try:
        await pool.open(wait=True, timeout=10)

        async with pool.connection() as conn, conn.transaction():

            cursor = await conn.execute("""
                    INSERT INTO security.organizations (
                        organization_id,
                        name
                    )
                    VALUES (%s, 'relay-development')
                    ON CONFLICT (name)
                    DO UPDATE SET name = EXCLUDED.name
                    RETURNING organization_id
                """, (uuid4(),))

            org_id = (await cursor.fetchone())[0]

            await conn.execute("""
                    INSERT INTO security.organization_policies (
                        organization_id
                    )
                    VALUES (%s)
                    ON CONFLICT (organization_id)
                    DO NOTHING
                """, (org_id,))

            await conn.execute("""
                    INSERT INTO security.api_keys (
                        key_id,
                        organization_id,
                        key_name,
                        key_prefix,
                        key_hash,
                        role
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s
                    )
                """, (
                key_id,
                org_id,
                "local-development",
                generated.prefix,
                generated.digest,
                "developer",
            ))

        descriptor = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )

        with os.fdopen(descriptor, "w") as file:
            file.write(
                f"RELAY_DEV_API_KEY={generated.plaintext}\n"
            )

        print("PASS: Development organization provisioned")
        print("PASS: Organization policy configured")
        print("PASS: Hashed API key stored")
        print("PASS: Local credential file created")

    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
