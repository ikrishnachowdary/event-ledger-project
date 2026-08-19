from __future__ import annotations

from prometheus_client import Counter, generate_latest
from starlette.responses import Response

REQUEST_COUNT = Counter(
    "event_ledger_http_requests_total",
    "Total HTTP requests handled by the service",
    ["service", "method", "path", "status_code"],
)


def record_request(
    service: str,
    method: str,
    path: str,
    status_code: int,
) -> None:
    REQUEST_COUNT.labels(
        service=service,
        method=method,
        path=path,
        status_code=str(status_code),
    ).inc()


def metrics_response() -> Response:
    return Response(
        content=generate_latest(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )