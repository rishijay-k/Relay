from uuid import UUID

from analytics.events import (
    ProviderAttemptEvent,
    RequestEvent,
)
from routing.engine import RoutingResult


def build_success_event(
    requested_model: str,
    result: RoutingResult,
    latency_ms: float,
    organization_id: UUID | None = None,
) -> RequestEvent:

    usage = result.response.usage

    attempts = [
        ProviderAttemptEvent(
            provider=attempt["provider"],
            attempt_number=index,
            status=attempt["status"],
            latency_ms=attempt["latency_ms"],
            error_type=(
                attempt.get("error")
                or attempt.get("reason")
            ),
        )
        for index, attempt in enumerate(
            result.attempts,
            start=1,
        )
    ]

    return RequestEvent(
               requested_model=requested_model,
               served_model=result.response.model,
               provider=result.provider,
               status_code=200,
               prompt_tokens=usage.prompt_tokens,
               completion_tokens=usage.completion_tokens,
               latency_ms=latency_ms,
               fallback_used=len(result.attempts) > 1,
               is_simulated=result.provider.startswith('mock-'),
               attempts=attempts,
               organization_id=organization_id,
           )
