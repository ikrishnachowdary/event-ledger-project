from __future__ import annotations

import os


SERVICE_NAME = "event-gateway"
DATABASE_URL = os.getenv("GATEWAY_DATABASE_URL", "sqlite:///./data/gateway.db")

ACCOUNT_SERVICE_URL = os.getenv(
    "ACCOUNT_SERVICE_URL",
    "http://localhost:8001",
).rstrip("/")

REQUEST_TIMEOUT_SECONDS = float(
    os.getenv("REQUEST_TIMEOUT_SECONDS", "1.5")
)

RETRY_ATTEMPTS = int(
    os.getenv("RETRY_ATTEMPTS", "2")
)

CIRCUIT_BREAKER_FAILURE_THRESHOLD = int(
    os.getenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "3")
)

CIRCUIT_BREAKER_RECOVERY_SECONDS = float(
    os.getenv("CIRCUIT_BREAKER_RECOVERY_SECONDS", "15")
)