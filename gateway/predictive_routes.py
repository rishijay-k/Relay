from datetime import UTC, datetime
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

from agents.investigation import build_investigation
from analytics.predictive.anomaly import detect_usage_anomaly
from analytics.predictive.forecast import forecast_daily_usage
from analytics.predictive.latency import forecast_latency
from security.dependencies import authenticate_request
from security.identity import AuthenticatedIdentity

router = APIRouter(
    prefix="/v1/analytics",
    tags=["Predictive Analytics"],
)


def assess_budget_risk(
    forecast: dict,
    daily_budget: int,
) -> dict:

    result = {
        "daily_budget": daily_budget,
        "projected_utilization_percent": None,
        "risk": "unknown",
        "scope": "real_successful_inference",
    }

    if forecast["status"] != "ready":
        return result

    expected = forecast["expected_daily_tokens"]

    utilization = (
        expected / daily_budget
    ) * 100

    if utilization >= 100:
        risk = "at_or_above_budget"

    elif utilization >= 80:
        risk = "near_budget"

    else:
        risk = "below_budget"

    return {
        **result,
        "projected_utilization_percent": round(
            utilization, 2
        ),
        "risk": risk,
    }


@router.get("/forecast")
async def get_forecast(
    request: Request,
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(authenticate_request),
    ],
    horizon: Annotated[
        int, Query(ge=1, le=30)
    ] = 7,
):

    service = getattr(
        request.app.state,
        "forecast_history_service",
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Forecast service unavailable",
        )

    try:

        history = await service.load(
            identity.organization_id
        )

    except (
        PostgreSQLError,
        PoolClosed,
        PoolTimeout,
        TimeoutError,
    ) as exc:

        raise HTTPException(
            status_code=503,
            detail="Forecast service unavailable",
        ) from exc

    forecast = forecast_daily_usage(
        history,
        horizon=horizon,
    )

    return {
        "organization_id": str(
            identity.organization_id
        ),
        "organization": identity.organization_name,
        "timezone": "UTC",
        "data_scope": "real_successful_inference",
        **forecast,
        "budget_risk": assess_budget_risk(
            forecast,
            identity.daily_token_budget,
        ),
    }


@router.get("/anomalies")
async def get_anomalies(
    request: Request,
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(authenticate_request),
    ],
):

    service = getattr(
        request.app.state,
        "forecast_history_service",
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Anomaly detection unavailable",
        )

    try:
        history = await service.load(
            identity.organization_id
        )

    except (
        PostgreSQLError,
        PoolClosed,
        PoolTimeout,
        TimeoutError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail="Anomaly detection unavailable",
        ) from exc

    return {
        "organization_id": str(
            identity.organization_id
        ),
        "organization": identity.organization_name,
        "timezone": "UTC",
        "data_scope": "real_successful_inference",
        **detect_usage_anomaly(history),
    }


@router.get("/latency-forecast")
async def get_latency_forecast(
    request: Request,
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(authenticate_request),
    ],
    provider: Annotated[
        str, Query(min_length=1, max_length=100)
    ],
    horizon: Annotated[
        int, Query(ge=1, le=30)
    ] = 7,
    slo_ms: Annotated[
        float, Query(gt=0, le=600000)
    ] = 3000,
):

    service = getattr(
        request.app.state,
        "forecast_history_service",
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Latency forecast unavailable",
        )

    as_of = datetime.now(UTC).date()

    try:

        history = await service.load_latency(
            identity.organization_id,
            provider,
            as_of,
        )

    except (
        PostgreSQLError,
        PoolClosed,
        PoolTimeout,
        TimeoutError,
    ) as exc:

        raise HTTPException(
            status_code=503,
            detail="Latency forecast unavailable",
        ) from exc

    return {
        "organization_id": str(
            identity.organization_id
        ),
        "organization": identity.organization_name,
        "provider": provider,
        "timezone": "UTC",
        "data_scope": "real_successful_inference",
        **forecast_latency(
            history,
            as_of=as_of,
            horizon=horizon,
            slo_ms=slo_ms,
        ),
    }


@router.get("/investigation")
async def get_investigation(
    request: Request,
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(authenticate_request),
    ],
    provider: Annotated[
        str, Query(min_length=1, max_length=100)
    ],
    slo_ms: Annotated[
        float, Query(gt=0, le=600000)
    ] = 3000,
):

    service = getattr(
        request.app.state,
        "forecast_history_service",
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Investigation service unavailable",
        )

    as_of = datetime.now(UTC).date()

    try:
        history = await service.load(
            identity.organization_id
        )

        latency_history = await service.load_latency(
            identity.organization_id,
            provider,
            as_of,
        )

    except (
        PostgreSQLError,
        PoolClosed,
        PoolTimeout,
        TimeoutError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail="Investigation service unavailable",
        ) from exc

    forecast = forecast_daily_usage(history)

    anomaly = detect_usage_anomaly(history)

    latency = forecast_latency(
        latency_history,
        as_of=as_of,
        slo_ms=slo_ms,
    )

    budget_risk = assess_budget_risk(
        forecast,
        identity.daily_token_budget,
    )

    return {
        "organization_id": str(
            identity.organization_id
        ),
        "organization": identity.organization_name,
        "provider": provider,
        "timezone": "UTC",
        "data_scope": "real_successful_inference",
        **build_investigation(
            forecast,
            anomaly,
            latency,
            budget_risk,
        ),
    }
