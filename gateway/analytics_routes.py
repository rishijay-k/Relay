from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)
from psycopg import Error as PostgreSQLError
from psycopg_pool import PoolClosed, PoolTimeout

from security.dependencies import authenticate_request
from security.identity import AuthenticatedIdentity

router = APIRouter(
    prefix="/v1/analytics",
    tags=["Analytics"],
)


@router.get("/usage")
async def get_usage(
    request: Request,
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(authenticate_request),
    ],
    days: Annotated[int, Query(ge=1, le=90)] = 7,
):

    service = getattr(
        request.app.state,
        "tenant_usage_service",
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Analytics service unavailable",
        )

    try:
        rows = await service.daily_usage(
            identity.organization_id,
            days,
        )

    except (
        PostgreSQLError,
        PoolClosed,
        PoolTimeout,
        TimeoutError,
    ) as exc:

        raise HTTPException(
            status_code=503,
            detail="Analytics service unavailable",
        ) from exc

    return {
        "organization_id": str(identity.organization_id),
        "organization": identity.organization_name,
        "days": days,
        "timezone": "UTC",
        "usage": rows,
        "total_requests": sum(
            row["requests"] for row in rows
        ),
        "total_tokens": sum(
            row["total_tokens"] for row in rows
        ),
    }
