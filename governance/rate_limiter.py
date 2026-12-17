import hashlib
import math
from dataclasses import dataclass
from pathlib import Path

from redis.asyncio import Redis
from redis.exceptions import RedisError

LUA_SCRIPT = (
    Path(__file__).parent
    / "lua"
    / "token_bucket.lua"
).read_text()


class RateLimiterUnavailableError(Exception):
    pass


@dataclass(frozen=True)
class RateLimitPolicy:
    capacity: int = 10
    refill_rate: float = 2.0

    def __post_init__(self):
        if self.capacity < 1:
            raise ValueError("Capacity must be positive")

        if (
            not math.isfinite(self.refill_rate)
            or self.refill_rate <= 0
        ):
            raise ValueError(
                "Refill rate must be positive and finite"
            )


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    remaining: int
    retry_after_ms: int
    limit: int


class RedisRateLimiter:

    def __init__(
        self,
        client: Redis,
        policy: RateLimitPolicy,
        namespace: str = "relay:ratelimit",
    ):
        self.client = client
        self.policy = policy
        self.namespace = namespace
        self.script = client.register_script(LUA_SCRIPT)

    def key_for(self, identity: str) -> str:
        digest = hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()

        return f"{self.namespace}:{digest}"

    async def acquire(
        self,
        identity: str,
        requested: int = 1,
    ) -> RateLimitResult:

        if not identity:
            raise ValueError("Client identity is required")

        if (
            not isinstance(requested, int)
            or requested < 1
            or requested > self.policy.capacity
        ):
            raise ValueError("Invalid requested token count")

        try:
            result = await self.script(
                keys=[self.key_for(identity)],
                args=[
                    self.policy.capacity,
                    self.policy.refill_rate,
                    requested,
                ],
            )

        except RedisError as exc:
            raise RateLimiterUnavailableError(
                "Rate limiting infrastructure unavailable"
            ) from exc

        return RateLimitResult(
            allowed=bool(result[0]),
            remaining=int(result[1]),
            retry_after_ms=int(result[2]),
            limit=self.policy.capacity,
        )
