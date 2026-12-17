from redis.asyncio import Redis

from governance.config import settings
from governance.rate_limiter import (
    RateLimitPolicy,
    RedisRateLimiter,
)


def create_rate_limiter():
    client = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )

    limiter = RedisRateLimiter(
        client=client,
        policy=RateLimitPolicy(
            capacity=settings.rate_limit_capacity,
            refill_rate=settings.rate_limit_refill,
        ),
    )

    return client, limiter
