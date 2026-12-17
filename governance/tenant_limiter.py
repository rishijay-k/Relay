from redis.asyncio import Redis

from governance.rate_limiter import (
    RateLimitPolicy,
    RateLimitResult,
    RedisRateLimiter,
)
from security.identity import AuthenticatedIdentity


class TenantRateLimiter:

    def __init__(self, client: Redis):
        self.client = client

    async def acquire(
        self,
        identity: AuthenticatedIdentity,
    ) -> RateLimitResult:

        limiter = RedisRateLimiter(
            client=self.client,
            policy=RateLimitPolicy(
                capacity=identity.rate_limit_capacity,
                refill_rate=identity.rate_limit_refill,
            ),
            namespace="relay:ratelimit:organization",
        )

        return await limiter.acquire(
            str(identity.organization_id)
        )
