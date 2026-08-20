from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum


class CircuitState(StrEnum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitOpenError(Exception):
    """Raised when a request is rejected because the circuit is open."""


@dataclass
class CircuitBreaker:
    failure_threshold: int
    recovery_timeout_seconds: float
    state: CircuitState = CircuitState.CLOSED
    consecutive_failures: int = 0
    opened_at: datetime | None = None

    def allow_request(self) -> bool:
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            if self.opened_at is None:
                return False

            elapsed = datetime.now(UTC) - self.opened_at
            if elapsed >= timedelta(seconds=self.recovery_timeout_seconds):
                self.state = CircuitState.HALF_OPEN
                return True

            return False

        return True

    def record_success(self) -> None:
        self.state = CircuitState.CLOSED
        self.consecutive_failures = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.consecutive_failures += 1

        if self.state == CircuitState.HALF_OPEN:
            self._open()
            return

        if self.consecutive_failures >= self.failure_threshold:
            self._open()

    def _open(self) -> None:
        self.state = CircuitState.OPEN
        self.opened_at = datetime.now(UTC)