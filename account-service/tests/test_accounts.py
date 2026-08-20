from __future__ import annotations

from fastapi.testclient import TestClient


def transaction_payload(
    *,
    event_id: str,
    transaction_type: str = "CREDIT",
    amount: float = 150.00,
    currency: str = "USD",
    event_timestamp: str = "2026-05-15T14:02:11Z",
) -> dict:
    return {
        "eventId": event_id,
        "type": transaction_type,
        "amount": amount,
        "currency": currency,
        "eventTimestamp": event_timestamp,
        "metadata": {
            "source": "pytest",
        },
    }


def apply_transaction(
    client: TestClient,
    account_id: str,
    payload: dict,
    trace_id: str | None = None,
):
    headers = {"X-Trace-ID": trace_id} if trace_id else {}
    return client.post(
        f"/accounts/{account_id}/transactions",
        json=payload,
        headers=headers,
    )


def test_health_reports_service_and_database_status(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "service": "account-service",
        "status": "ok",
        "database": "connected",
    }
    assert response.headers["x-trace-id"]


def test_credit_increases_balance(client: TestClient) -> None:
    response = apply_transaction(
        client,
        "acct-credit",
        transaction_payload(event_id="evt-credit-001", amount=150.00),
    )

    assert response.status_code == 201
    assert response.json()["duplicate"] is False

    balance_response = client.get("/accounts/acct-credit/balance")

    assert balance_response.status_code == 200
    assert balance_response.json() == {
        "accountId": "acct-credit",
        "currency": "USD",
        "balance": 150.00,
        "transactionCount": 1,
    }


def test_debit_reduces_balance(client: TestClient) -> None:
    apply_transaction(
        client,
        "acct-debit",
        transaction_payload(event_id="evt-credit-002", amount=150.00),
    )
    apply_transaction(
        client,
        "acct-debit",
        transaction_payload(
            event_id="evt-debit-001",
            transaction_type="DEBIT",
            amount=40.25,
        ),
    )

    balance_response = client.get("/accounts/acct-debit/balance")

    assert balance_response.status_code == 200
    assert balance_response.json()["balance"] == 109.75
    assert balance_response.json()["transactionCount"] == 2


def test_duplicate_event_does_not_change_balance(client: TestClient) -> None:
    payload = transaction_payload(event_id="evt-duplicate-001", amount=75.50)

    first_response = apply_transaction(client, "acct-duplicate", payload)
    duplicate_response = apply_transaction(client, "acct-duplicate", payload)
    balance_response = client.get("/accounts/acct-duplicate/balance")

    assert first_response.status_code == 201
    assert first_response.json()["duplicate"] is False

    assert duplicate_response.status_code == 201
    assert duplicate_response.json()["duplicate"] is True

    assert balance_response.json()["balance"] == 75.50
    assert balance_response.json()["transactionCount"] == 1


def test_out_of_order_events_produce_correct_balance(client: TestClient) -> None:
    apply_transaction(
        client,
        "acct-out-of-order",
        transaction_payload(
            event_id="evt-later",
            transaction_type="DEBIT",
            amount=30.00,
            event_timestamp="2026-05-15T16:00:00Z",
        ),
    )
    apply_transaction(
        client,
        "acct-out-of-order",
        transaction_payload(
            event_id="evt-earlier",
            transaction_type="CREDIT",
            amount=100.00,
            event_timestamp="2026-05-15T14:00:00Z",
        ),
    )

    balance_response = client.get("/accounts/acct-out-of-order/balance")

    assert balance_response.status_code == 200
    assert balance_response.json()["balance"] == 70.00
    assert balance_response.json()["transactionCount"] == 2


def test_account_history_is_newest_first(client: TestClient) -> None:
    apply_transaction(
        client,
        "acct-history",
        transaction_payload(
            event_id="evt-history-early",
            amount=10.00,
            event_timestamp="2026-05-15T10:00:00Z",
        ),
    )
    apply_transaction(
        client,
        "acct-history",
        transaction_payload(
            event_id="evt-history-late",
            amount=20.00,
            event_timestamp="2026-05-15T12:00:00Z",
        ),
    )

    response = client.get("/accounts/acct-history")

    assert response.status_code == 200
    transactions = response.json()["recentTransactions"]
    assert [item["eventId"] for item in transactions] == [
        "evt-history-late",
        "evt-history-early",
    ]


def test_invalid_transaction_type_is_rejected(client: TestClient) -> None:
    response = apply_transaction(
        client,
        "acct-validation",
        transaction_payload(
            event_id="evt-invalid-type",
            transaction_type="TRANSFER",
        ),
    )

    assert response.status_code == 422


def test_zero_amount_is_rejected(client: TestClient) -> None:
    response = apply_transaction(
        client,
        "acct-validation",
        transaction_payload(
            event_id="evt-zero-amount",
            amount=0,
        ),
    )

    assert response.status_code == 422


def test_trace_id_is_echoed_in_response(client: TestClient) -> None:
    trace_id = "account-trace-test-001"

    response = apply_transaction(
        client,
        "acct-trace",
        transaction_payload(event_id="evt-trace-001"),
        trace_id=trace_id,
    )

    assert response.status_code == 201
    assert response.headers["x-trace-id"] == trace_id