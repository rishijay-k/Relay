from collections.abc import Awaitable, Callable

from fastapi import HTTPException, Request, Response
from psycopg import Error as PostgreSQLError
from psycopg_pool import PoolClosed, PoolTimeout

from gateway.schemas import ChatCompletionRequest
from routing.engine import RoutingResult
from security.identity import AuthenticatedIdentity


def estimate_tokens(
    request: ChatCompletionRequest,
) -> int:

    prompt_estimate = sum(
        len(message.content.encode("utf-8")) + 16
        for message in request.messages
    )

    return prompt_estimate + request.max_tokens + 32


async def route_with_budget(
    http_request: Request,
    response: Response,
    identity: AuthenticatedIdentity,
    request: ChatCompletionRequest,
    route: Callable[
        [ChatCompletionRequest],
        Awaitable[RoutingResult],
    ],
) -> RoutingResult:

    service = getattr(
        http_request.app.state,
        "token_budget_service",
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Token budget service unavailable",
        )

    try:

        reservation_id = await service.reserve(
            identity.organization_id,
            estimate_tokens(request),
        )

    except (
        PostgreSQLError,
        PoolClosed,
        PoolTimeout,
        TimeoutError,
        ValueError,
    ) as exc:

        raise HTTPException(
            status_code=503,
            detail="Token budget reservation unavailable",
        ) from exc

    if reservation_id is None:

        raise HTTPException(
            status_code=429,
            detail="Organization daily token budget exceeded",
        )

    # Retain the reservation if inference fails.
    # Provider consumption may be unknown.

    result = await route(request)

    actual_tokens = (
        result.response.usage.total_tokens
    )

    try:

        await service.settle(
            reservation_id,
            actual_tokens,
        )

    except (
        PostgreSQLError,
        PoolClosed,
        PoolTimeout,
        TimeoutError,
        ValueError,
    ) as exc:

        raise HTTPException(
            status_code=503,
            detail="Token budget settlement unavailable",
        ) from exc

    response.headers[
        "X-Relay-Reservation-ID"
    ] = str(reservation_id)

    return result
