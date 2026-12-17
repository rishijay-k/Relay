from providers.registry import PROVIDERS
from routing.circuit_breaker import CircuitBreaker

CIRCUITS = {
    name: CircuitBreaker(
        failure_threshold=3,
        recovery_timeout=30.0,
    )
    for name in PROVIDERS
}


def reset_all_circuits():
    for circuit in CIRCUITS.values():
        circuit.reset()
