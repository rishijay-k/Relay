import math
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response

from governance.rate_limiter import RateLimiterUnavailableError
from security.dependencies import require_inference_access
from security.identity import AuthenticatedIdentity


async def enforce_rate_limit(
    request: Request,
    response: Response,
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(require_inference_access),
    ],
):

    limiter = getattr(
        request.app.state,
        "rate_limiter",
        None,
    )

    if limiter is None:
        raise HTTPException(
            status_code=503,
            detail="Rate limiter unavailable",
        )

    try:
        result = await limiter.acquire(identity)

    except RateLimiterUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail="Rate limiting infrastructure unavailable",
        ) from exc

    headers = {
        "X-RateLimit-Limit": str(result.limit),
        "X-RateLimit-Remaining": str(result.remaining),
    }

    if not result.allowed:

        headers["Retry-After"] = str(
            max(
                1,
                math.ceil(result.retry_after_ms / 1000),
            )
        )

        raise HTTPException(
            status_code=429,
            detail="Organization rate limit exceeded",
            headers=headers,
        )

    response.headers.update(headers)
