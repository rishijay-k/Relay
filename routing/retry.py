import asyncio
import random
import time
from dataclasses import dataclass

from providers.errors import ProviderError


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 0.25
    max_delay: float = 2.0
    jitter: float = 0.10

    def __post_init__(self):
        if self.max_attempts < 1:
            raise ValueError("At least one attempt required")

        if min(
            self.base_delay,
            self.max_delay,
            self.jitter,
        ) < 0:
            raise ValueError("Negative delay not permitted")

    def delay(self, attempt: int) -> float:
        exponential = self.base_delay * (2 ** (attempt - 1))

        return min(
            self.max_delay,
            exponential + random.uniform(0, self.jitter),
        )


async def execute_with_retry(
    operation,
    policy: RetryPolicy,
    deadline: float,
):
    for attempt in range(1, policy.max_attempts + 1):

        remaining = deadline - time.monotonic()

        if remaining <= 0:
            raise TimeoutError("Retry deadline exceeded")

        try:
            return await asyncio.wait_for(
                operation(),
                timeout=remaining,
            )

        except ProviderError as exc:

            if not exc.retryable:
                raise

            if attempt >= policy.max_attempts:
                raise

            delay = policy.delay(attempt)

            if time.monotonic() + delay >= deadline:
                raise TimeoutError(
                    "Insufficient retry time"
                ) from exc

            await asyncio.sleep(delay)
