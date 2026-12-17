import time
from enum import Enum


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.opened_at = 0.0
        self.probe_in_progress = False
        self.generation = 0

    def acquire(self) -> int | None:

        if self.state == CircuitState.OPEN:
            elapsed = time.monotonic() - self.opened_at

            if elapsed < self.recovery_timeout:
                return None

            self.state = CircuitState.HALF_OPEN

        if self.state == CircuitState.HALF_OPEN:
            if self.probe_in_progress:
                return None

            self.probe_in_progress = True

        return self.generation

    def record_success(self, generation: int):
        if generation != self.generation:
            return

        if self.state == CircuitState.HALF_OPEN:
            self.reset()

        elif self.state == CircuitState.CLOSED:
            self.failure_count = 0

    def record_failure(self, generation: int):
        if generation != self.generation:
            return

        self.failure_count += 1
        self.probe_in_progress = False

        if (
            self.state == CircuitState.HALF_OPEN
            or self.failure_count >= self.failure_threshold
        ):
            self.state = CircuitState.OPEN
            self.opened_at = time.monotonic()
            self.generation += 1

    def release(self, generation: int):
        if generation == self.generation:
            self.probe_in_progress = False

    def reset(self):
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.opened_at = 0.0
        self.probe_in_progress = False
        self.generation += 1

    def snapshot(self):
        return {
            "state": self.state.value,
            "failure_count": self.failure_count,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
            "probe_in_progress": self.probe_in_progress,
        }
