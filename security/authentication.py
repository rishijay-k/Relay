from psycopg_pool import AsyncConnectionPool

from security.identity import (
    AuthenticatedIdentity,
    AuthenticationError,
)
from security.keys import (
    extract_key_prefix,
    verify_api_key,
)


class AuthenticationService:

    def __init__(
        self,
        pool: AsyncConnectionPool,
    ):
        self.pool = pool

    async def authenticate(
        self,
        api_key: str,
    ) -> AuthenticatedIdentity:

        if len(api_key) > 256:
            raise AuthenticationError(
                "Invalid API credentials"
            )

        try:
            prefix = extract_key_prefix(api_key)

        except ValueError as exc:
            raise AuthenticationError(
                "Invalid API credentials"
            ) from exc

        async with self.pool.connection() as conn:

            cursor = await conn.execute(
                """
                SELECT
                    k.key_id,
                    k.organization_id,
                    o.name,
                    k.role,
                    k.key_hash,
                    p.rate_limit_capacity,
                    p.rate_limit_refill,
                    p.daily_token_budget
                FROM security.api_keys k

                JOIN security.organizations o
                    ON o.organization_id =
                        k.organization_id

                JOIN security.organization_policies p
                    ON p.organization_id =
                        k.organization_id

                WHERE k.key_prefix = %s

                  AND k.is_active = TRUE
                  AND o.is_active = TRUE
                  AND k.revoked_at IS NULL

                  AND (
                      k.expires_at IS NULL
                      OR k.expires_at > NOW()
                  )
                """,
                (prefix,),
            )

            row = await cursor.fetchone()

        if row is None:
            raise AuthenticationError(
                "Invalid API credentials"
            )

        if not verify_api_key(
            api_key,
            row[4],
        ):
            raise AuthenticationError(
                "Invalid API credentials"
            )

        return AuthenticatedIdentity(
            key_id=row[0],
            organization_id=row[1],
            organization_name=row[2],
            role=row[3],
            rate_limit_capacity=row[5],
            rate_limit_refill=row[6],
            daily_token_budget=row[7],
        )
