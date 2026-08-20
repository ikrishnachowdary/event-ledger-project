from __future__ import annotations

from fastapi.testclient import TestClient

from app.account_client import AccountServiceUnavailableError
from app.circuit_breaker import CircuitBreaker, CircuitOpenError
from tests.conftest import FakeAccountServiceClient


def event_payload(event_id: str) -> dict:
    return {
        "eventId": event_id,
        "accountId": "acct-resiliency",
        "type": "CREDIT",
        "amount": 10.00,
        "currency": "USD",
        "eventTimestamp": "2026-05-15T14:02:11Z",
    }


def test_gateway_returns_503_when_account_service_is_unavailable(
    client: TestClient,
    fake_account_client: FakeAccountServiceClient,
) -> None:
    fake_account_client.error_to_raise = AccountServiceUnavailableError(
        "simulated account-service outage"
    )

    response = client.post("/events", json=event_payload("evt-service-down-001"))

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Account Service is currently unavailable. Please retry later."
    )

    event_response = client.get("/events/evt-service-down-001")
    assert event_response.status_code == 404


def test_circuit_breaker_opens_after_repeated_failures() -> None:
    breaker = CircuitBreaker(
        failure_threshold=3,
        recovery_timeout_seconds=60,
    )

    assert breaker.allow_request() is True

    breaker.record_failure()
    breaker.record_failure()
    assert breaker.allow_request() is True

    breaker.record_failure()

    assert breaker.allow_request() is False

    try:
        if not breaker.allow_request():
            raise CircuitOpenError("account service circuit breaker is open")
    except CircuitOpenError:
        pass
    else:
        raise AssertionError("Expected the circuit breaker to reject the request")


def test_gateway_still_serves_local_event_reads_when_downstream_is_unavailable(
    client: TestClient,
    fake_account_client: FakeAccountServiceClient,
) -> None:
    created_response = client.post(
        "/events",
        json=event_payload("evt-local-read-001"),
    )
    assert created_response.status_code == 201

    fake_account_client.error_to_raise = AccountServiceUnavailableError(
        "simulated account-service outage"
    )

    read_response = client.get("/events/evt-local-read-001")
    list_response = client.get("/events?account=acct-resiliency")

    assert read_response.status_code == 200
    assert read_response.json()["eventId"] == "evt-local-read-001"

    assert list_response.status_code == 200
    assert [event["eventId"] for event in list_response.json()] == [
        "evt-local-read-001"
    ]