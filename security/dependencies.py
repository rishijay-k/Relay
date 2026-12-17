from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from psycopg import Error as PostgreSQLError
from psycopg_pool import PoolClosed, PoolTimeout

from security.identity import (
    AuthenticatedIdentity,
    AuthenticationError,
    AuthorizationError,
    require_role,
)

bearer = HTTPBearer(auto_error=False)


async def authenticate_request(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer),
    ],
) -> AuthenticatedIdentity:

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    service = getattr(
        request.app.state,
        "authentication_service",
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable",
        )

    try:
        return await service.authenticate(
            credentials.credentials
        )

    except AuthenticationError as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid API credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    except (
        PostgreSQLError,
        PoolTimeout,
        PoolClosed,
        TimeoutError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable",
        ) from exc


async def require_inference_access(
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(authenticate_request),
    ],
) -> AuthenticatedIdentity:

    try:
        require_role(
            identity,
            {"admin", "developer"},
        )

    except AuthorizationError as exc:
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions",
        ) from exc

    return identity
