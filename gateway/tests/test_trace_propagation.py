from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import FakeAccountServiceClient

def test_gateway_forwards_trace_id_to_account_service(
    client: TestClient,
    fake_account_client: FakeAccountServiceClient,
) -> None:
    trace_id = "gateway-trace-test-001"

    response = client.post(
        "/events",
        headers={"X-Trace-ID": trace_id},
        json={
            "eventId": "evt-trace-001",
            "accountId": "acct-trace",
            "type": "CREDIT",
            "amount": 99.99,
            "currency": "USD",
            "eventTimestamp": "2026-05-15T14:02:11Z",
        },
    )

    assert response.status_code == 201
    assert response.headers["x-trace-id"] == trace_id
    assert fake_account_client.calls[0]["trace_id"] == trace_id