
from __future__ import annotations

from app.config import SERVICE_NAME
from app.metrics import record_request

import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from event_ledger_common.tracing import TRACE_HEADER, get_or_create_trace_id


class TraceAndLoggingMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, logger) -> None:
        super().__init__(app)
        self.logger = logger

    async def dispatch(self, request: Request, call_next) -> Response:
        trace_id = get_or_create_trace_id(request.headers.get(TRACE_HEADER))
        request.state.trace_id = trace_id

        started_at = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)
            self.logger.exception(
                "request failed",
                extra={
                    "trace_id": trace_id,
                    "extra_fields": {
                        "method": request.method,
                        "path": request.url.path,
                        "duration_ms": elapsed_ms,
                    },
                },
            )
            raise

        elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)
        response.headers[TRACE_HEADER] = trace_id

        self.logger.info(
            "request completed",
            extra={
                "trace_id": trace_id,
                "extra_fields": {
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": elapsed_ms,
                },
            },
        )

        record_request(
            service=SERVICE_NAME,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
        )

        return response