from __future__ import annotations

import time
from typing import Any

import httpx

from app.circuit_breaker import CircuitBreaker, CircuitOpenError
from app.config import (
    ACCOUNT_SERVICE_URL,
    REQUEST_TIMEOUT_SECONDS,
    RETRY_ATTEMPTS,
)
from event_ledger_common.tracing import TRACE_HEADER


class AccountServiceUnavailableError(Exception):
    """Raised when Account Service cannot safely accept a transaction."""


class AccountServiceClient:
    def __init__(
        self,
        circuit_breaker: CircuitBreaker,
        logger,
        base_url: str = ACCOUNT_SERVICE_URL,
        timeout_seconds: float = REQUEST_TIMEOUT_SECONDS,
        retry_attempts: int = RETRY_ATTEMPTS,
    ) -> None:
        self.circuit_breaker = circuit_breaker
        self.logger = logger
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.retry_attempts = retry_attempts

    def apply_transaction(
        self,
        *,
        account_id: str,
        payload: dict[str, Any],
        trace_id: str,
    ) -> dict[str, Any]:
        if not self.circuit_breaker.allow_request():
            self.logger.warning(
                "account service circuit is open",
                extra={
                    "trace_id": trace_id,
                    "extra_fields": {
                        "account_id": account_id,
                        "circuit_state": self.circuit_breaker.state,
                    },
                },
            )
            raise CircuitOpenError("account service circuit breaker is open")

        url = f"{self.base_url}/accounts/{account_id}/transactions"
        headers = {TRACE_HEADER: trace_id}
        retryable_status_codes = {502, 503, 504}
        last_error: Exception | None = None

        for attempt in range(1, self.retry_attempts + 1):
            try:
                response = httpx.post(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )

                if response.status_code in retryable_status_codes:
                    raise AccountServiceUnavailableError(
                        f"account service returned HTTP {response.status_code}"
                    )

                response.raise_for_status()
                self.circuit_breaker.record_success()

                self.logger.info(
                    "account transaction applied",
                    extra={
                        "trace_id": trace_id,
                        "extra_fields": {
                            "account_id": account_id,
                            "attempt": attempt,
                            "downstream_status_code": response.status_code,
                        },
                    },
                )

                return response.json()

            except (
                httpx.TimeoutException,
                httpx.NetworkError,
                AccountServiceUnavailableError,
            ) as error:
                last_error = error

                self.logger.warning(
                    "account service call failed",
                    extra={
                        "trace_id": trace_id,
                        "extra_fields": {
                            "account_id": account_id,
                            "attempt": attempt,
                            "max_attempts": self.retry_attempts,
                            "error_type": type(error).__name__,
                            "error": str(error),
                        },
                    },
                )

                if attempt < self.retry_attempts:
                    time.sleep(0.1 * (2 ** (attempt - 1)))

            except httpx.HTTPStatusError as error:
                self.circuit_breaker.record_failure()

                self.logger.error(
                    "account service returned non-retryable error",
                    extra={
                        "trace_id": trace_id,
                        "extra_fields": {
                            "account_id": account_id,
                            "status_code": error.response.status_code,
                        },
                    },
                )
                raise AccountServiceUnavailableError(
                    "account service rejected the transaction"
                ) from error

        self.circuit_breaker.record_failure()
        raise AccountServiceUnavailableError(
            "account service is unavailable after retry attempts"
        ) from last_error