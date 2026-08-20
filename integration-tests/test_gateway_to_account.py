from __future__ import annotations

import os
from uuid import uuid4

import httpx
import pytest


GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:8000")
ACCOUNT_SERVICE_URL = os.getenv(
    "ACCOUNT_SERVICE_URL",
    "http://localhost:8001",
)


def test_gateway_to_account_service_flow() -> None:
    suffix = uuid4().hex[:8]
    event_id = f"evt-integration-{suffix}"
    account_id = f"acct-integration-{suffix}"
    trace_id = f"trace-integration-{suffix}"

    event_payload = {
        "eventId": event_id,
        "accountId": account_id,
        "type": "CREDIT",
        "amount": 125.50,
        "currency": "USD",
        "eventTimestamp": "2026-05-15T14:02:11Z",
        "metadata": {
            "source": "integration-test",
        },
    }

    with httpx.Client(timeout=5.0) as client:
        gateway_health = client.get(f"{GATEWAY_URL}/health")
        account_health = client.get(f"{ACCOUNT_SERVICE_URL}/health")

        assert gateway_health.status_code == 200
        assert account_health.status_code == 200

        created_event = client.post(
            f"{GATEWAY_URL}/events",
            json=event_payload,
            headers={"X-Trace-ID": trace_id},
        )

        assert created_event.status_code == 201
        assert created_event.headers["x-trace-id"] == trace_id
        assert created_event.json()["eventId"] == event_id

        stored_event = client.get(
            f"{GATEWAY_URL}/events/{event_id}",
        )

        assert stored_event.status_code == 200
        assert stored_event.json()["eventId"] == event_id

        balance = client.get(
            f"{ACCOUNT_SERVICE_URL}/accounts/{account_id}/balance",
        )

        assert balance.status_code == 200
        assert balance.json() == {
            "accountId": account_id,
            "currency": "USD",
            "balance": 125.50,
            "transactionCount": 1,
        }