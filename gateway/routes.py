import logging
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg import Error as PostgreSQLError
from psycopg_pool import PoolClosed, PoolTimeout
from pydantic import ValidationError

from analytics.telemetry import build_success_event
from gateway.schemas import (
    ChatCompletionRequest,
    ChatCompletionResponse,
)
from governance.budgeted_routing import route_with_budget
from governance.dependencies import enforce_rate_limit
from routing.engine import routing_engine
from routing.exceptions import (
    AllProvidersUnavailableError,
    UnknownModelError,
)
from security.dependencies import require_inference_access
from security.identity import AuthenticatedIdentity

router = APIRouter(prefix="/v1")
logger = logging.getLogger("relay.telemetry")


@router.post(
    "/chat/completions",
    response_model=ChatCompletionResponse,
    dependencies=[
        Depends(require_inference_access),
        Depends(enforce_rate_limit),
    ],
)
async def chat_completions(
    request: ChatCompletionRequest,
    response: Response,
    http_request: Request,
    identity: Annotated[AuthenticatedIdentity, Depends(require_inference_access)],
):
    try:
        started = time.perf_counter()
        result = await route_with_budget(
            http_request,
            response,
            identity,
            request,
            routing_engine.route,
        )

        latency_ms = (
            time.perf_counter() - started
        ) * 1000

        writer = getattr(
            http_request.app.state,
            "event_writer",
            None,
        )

        if writer is not None:
            try:
                event = build_success_event(
                            request.model,
                            result,
                            latency_ms,
                            organization_id=identity.organization_id,
                        )

                await writer.write(event)

                response.headers["X-Relay-Request-ID"] = str(
                    event.request_id
                )

            except (
                PostgreSQLError,
                PoolTimeout,
                PoolClosed,
                ValidationError,
                TimeoutError,
                OSError,
            ) as exc:
                logger.error(
                    "Telemetry ingestion failed: %s",
                    type(exc).__name__,
                )


        response.headers["X-Relay-Provider"] = (
            result.provider
        )

        response.headers["X-Relay-Attempts"] = str(
            len(result.attempts)
        )

        response.headers["X-Relay-Fallback"] = (
            "true" if len(result.attempts) > 1
            else "false"
        )

        return result.response

    except UnknownModelError as exc:
        raise HTTPException(
            status_code=404,
            detail="Requested model is not registered",
        ) from exc

    except AllProvidersUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail="LLM providers unavailable",
        ) from exc


@router.get("/providers/status")
async def provider_status():
    from routing.circuits import CIRCUITS

    return {
        "providers": [
            {
                "name": name,
                **circuit.snapshot(),
            }
            for name, circuit in CIRCUITS.items()
        ]
    }
