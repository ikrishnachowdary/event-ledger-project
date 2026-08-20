from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import FakeAccountServiceClient

def event_payload(
    *,
    event_id: str,
    account_id: str = "acct-gateway-test",
    event_type: str = "CREDIT",
    amount: float = 150.00,
    currency: str = "USD",
    event_timestamp: str = "2026-05-15T14:02:11Z",
) -> dict:
    return {
        "eventId": event_id,
        "accountId": account_id,
        "type": event_type,
        "amount": amount,
        "currency": currency,
        "eventTimestamp": event_timestamp,
        "metadata": {
            "source": "pytest",
        },
    }


def create_event(
    client: TestClient,
    payload: dict,
    trace_id: str | None = None,
):
    headers = {"X-Trace-ID": trace_id} if trace_id else {}
    return client.post("/events", json=payload, headers=headers)


def test_health_reports_service_and_database_status(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "service": "event-gateway",
        "status": "ok",
        "database": "connected",
    }
    assert response.headers["x-trace-id"]


def test_create_event_persists_and_calls_account_service(
    client: TestClient,
    fake_account_client: FakeAccountServiceClient,
) -> None:
    payload = event_payload(event_id="evt-create-001")

    response = create_event(client, payload)

    assert response.status_code == 201
    assert response.json()["eventId"] == "evt-create-001"
    assert len(fake_account_client.calls) == 1
    assert fake_account_client.calls[0]["account_id"] == "acct-gateway-test"
    assert fake_account_client.calls[0]["payload"]["eventId"] == "evt-create-001"

    read_response = client.get("/events/evt-create-001")

    assert read_response.status_code == 200
    assert read_response.json()["eventId"] == "evt-create-001"


def test_duplicate_event_returns_original_without_downstream_call(
    client: TestClient,
    fake_account_client: FakeAccountServiceClient,
) -> None:
    payload = event_payload(event_id="evt-duplicate-001", amount=75.50)

    first_response = create_event(client, payload)
    duplicate_response = create_event(client, payload)

    assert first_response.status_code == 201
    assert duplicate_response.status_code == 200
    assert duplicate_response.json()["eventId"] == "evt-duplicate-001"
    assert len(fake_account_client.calls) == 1


def test_list_events_orders_by_event_timestamp(
    client: TestClient,
) -> None:
    account_id = "acct-ordering"

    later_event = event_payload(
        event_id="evt-later",
        account_id=account_id,
        event_type="DEBIT",
        amount=30.00,
        event_timestamp="2026-05-15T16:00:00Z",
    )
    earlier_event = event_payload(
        event_id="evt-earlier",
        account_id=account_id,
        event_type="CREDIT",
        amount=100.00,
        event_timestamp="2026-05-15T10:00:00Z",
    )

    assert create_event(client, later_event).status_code == 201
    assert create_event(client, earlier_event).status_code == 201

    response = client.get(f"/events?account={account_id}")

    assert response.status_code == 200
    assert [event["eventId"] for event in response.json()] == [
        "evt-earlier",
        "evt-later",
    ]


def test_unknown_event_returns_not_found(client: TestClient) -> None:
    response = client.get("/events/evt-not-found")

    assert response.status_code == 404
    assert response.json()["detail"] == "Event 'evt-not-found' was not found."


def test_invalid_event_type_is_rejected(client: TestClient) -> None:
    response = create_event(
        client,
        event_payload(
            event_id="evt-invalid-type",
            event_type="TRANSFER",
        ),
    )

    assert response.status_code == 422


def test_zero_amount_is_rejected(client: TestClient) -> None:
    response = create_event(
        client,
        event_payload(
            event_id="evt-zero-amount",
            amount=0,
        ),
    )

    assert response.status_code == 422