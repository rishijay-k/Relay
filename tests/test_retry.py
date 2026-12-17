import time

import pytest

from providers.errors import (
    PermanentProviderError,
    TransientProviderError,
)
from routing.retry import RetryPolicy, execute_with_retry


@pytest.mark.asyncio
async def test_success_without_retry():
    async def operation():
        return "success"

    result = await execute_with_retry(
        operation,
        RetryPolicy(),
        time.monotonic() + 5,
    )

    assert result == "success"


@pytest.mark.asyncio
async def test_transient_failure_recovers():
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1

        if calls < 3:
            raise TransientProviderError("Temporary failure")

        return "success"

    result = await execute_with_retry(
        operation,
        RetryPolicy(base_delay=0, jitter=0),
        time.monotonic() + 5,
    )

    assert result == "success"
    assert calls == 3


@pytest.mark.asyncio
async def test_permanent_failure_not_retried():
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1
        raise PermanentProviderError("Invalid request")

    with pytest.raises(PermanentProviderError):
        await execute_with_retry(
            operation,
            RetryPolicy(),
            time.monotonic() + 5,
        )

    assert calls == 1


@pytest.mark.asyncio
async def test_retry_exhaustion():
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1
        raise TransientProviderError("Unavailable")

    with pytest.raises(TransientProviderError):
        await execute_with_retry(
            operation,
            RetryPolicy(base_delay=0, jitter=0),
            time.monotonic() + 5,
        )

    assert calls == 3


@pytest.mark.asyncio
async def test_deadline_prevents_retry():
    async def operation():
        raise TransientProviderError("Unavailable")

    with pytest.raises(TimeoutError):
        await execute_with_retry(
            operation,
            RetryPolicy(base_delay=2, jitter=0),
            time.monotonic() + 0.1,
        )


@pytest.mark.asyncio
async def test_read_timeout_not_retried():
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1
        raise TimeoutError("Read timeout")

    with pytest.raises(TimeoutError):
        await execute_with_retry(
            operation,
            RetryPolicy(),
            time.monotonic() + 5,
        )

    assert calls == 1


def test_exponential_backoff():
    policy = RetryPolicy(
        base_delay=0.25,
        jitter=0,
        max_delay=2,
    )

    assert policy.delay(1) == 0.25
    assert policy.delay(2) == 0.5
    assert policy.delay(3) == 1.0
    assert policy.delay(4) == 2.0
    assert policy.delay(5) == 2.0


def test_invalid_retry_configuration():
    with pytest.raises(ValueError):
        RetryPolicy(max_attempts=0)
