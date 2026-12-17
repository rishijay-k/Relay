import logging
import time
from dataclasses import dataclass
from functools import partial

from gateway.schemas import (
    ChatCompletionRequest,
    ChatCompletionResponse,
)
from providers.registry import PROVIDERS
from routing.circuit_breaker import CircuitState
from routing.circuits import CIRCUITS
from routing.config import (
    FALLBACK_CHAINS,
    MODEL_TIMEOUTS,
    PROVIDER_TIMEOUT_SECONDS,
    ROUTING_TIMEOUTS,
    TOTAL_ROUTING_TIMEOUT_SECONDS,
)
from routing.exceptions import (
    AllProvidersUnavailableError,
    UnknownModelError,
)
from routing.retry import RetryPolicy, execute_with_retry

logger = logging.getLogger("relay.routing")


@dataclass
class RoutingResult:
    response: ChatCompletionResponse
    provider: str
    attempts: list[dict]


class RoutingEngine:

    async def route(
        self,
        request: ChatCompletionRequest,
    ) -> RoutingResult:

        if request.model in FALLBACK_CHAINS:
            candidates = FALLBACK_CHAINS[request.model]

        elif request.model in PROVIDERS:
            candidates = (request.model,)

        else:
            raise UnknownModelError(request.model)

        attempts = []

        deadline = (
            time.monotonic()
            + ROUTING_TIMEOUTS.get(
                request.model,
                MODEL_TIMEOUTS.get(
                    request.model,
                    TOTAL_ROUTING_TIMEOUT_SECONDS,
                ),
            )
        )

        for provider_name in candidates:

            remaining = deadline - time.monotonic()

            if remaining <= 0:
                break

            provider = PROVIDERS[provider_name]
            circuit = CIRCUITS[provider_name]

            generation = circuit.acquire()

            if generation is None:
                attempts.append({
                    "provider": provider_name,
                    "status": "skipped",
                    "reason": "circuit_unavailable",
                    "latency_ms": 0,
                })

                logger.warning(
                    "Circuit unavailable: %s",
                    provider_name,
                )

                continue

            started = time.perf_counter()

            try:
                provider_request = request.model_copy(
                    update={"model": provider_name}
                )

                provider_deadline = min(
                    deadline,
                    time.monotonic() + MODEL_TIMEOUTS.get(
                        provider_name,
                        PROVIDER_TIMEOUT_SECONDS,
                    ),
                )

                retry_policy = RetryPolicy(
                    max_attempts=(
                        1
                        if circuit.state == CircuitState.HALF_OPEN
                        else 3
                    ),
                )

                response = await execute_with_retry(
                    operation=partial(
                        provider.complete,
                        provider_request,
                    ),
                    policy=retry_policy,
                    deadline=provider_deadline,
                )

                circuit.record_success(generation)

                latency_ms = round(
                    (time.perf_counter() - started) * 1000,
                    2,
                )

                attempts.append({
                    "provider": provider_name,
                    "status": "success",
                    "latency_ms": latency_ms,
                })

                return RoutingResult(
                    response=response,
                    provider=provider_name,
                    attempts=attempts,
                )

            except (ConnectionError, TimeoutError) as exc:

                circuit.record_failure(generation)

                latency_ms = round(
                    (time.perf_counter() - started) * 1000,
                    2,
                )

                attempts.append({
                    "provider": provider_name,
                    "status": "failed",
                    "error": type(exc).__name__,
                    "latency_ms": latency_ms,
                })

                logger.warning(
                    "Provider %s failed: %s; circuit=%s",
                    provider_name,
                    type(exc).__name__,
                    circuit.state.value,
                )

            finally:
                circuit.release(generation)

        raise AllProvidersUnavailableError(attempts)


routing_engine = RoutingEngine()
