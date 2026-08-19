from __future__ import annotations

from uuid import uuid4

TRACE_HEADER = "X-Trace-ID"


def get_or_create_trace_id(value: str | None) -> str:
    return value.strip() if value and value.strip() else str(uuid4())