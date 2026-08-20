# Event Ledger

A two-service financial event ledger built with Python, FastAPI, SQLite, and Docker Compose.

The system accepts credit and debit events from upstream clients through a public Event Gateway. The Gateway validates and deduplicates events, persists its own event record, and synchronously calls an internal Account Service to apply the transaction and maintain account balances.

## Architecture

```text
Client / Swagger UI
        |
        v
+-------------------------+
| Event Gateway :8000     |
| - POST /events          |
| - Event idempotency     |
| - Gateway SQLite DB     |
| - Retry + circuit break |
+------------+------------+
             |
             | HTTP + X-Trace-ID
             v
+-------------------------+
| Account Service :8001   |
| - Apply transactions    |
| - Account balances      |
| - Account SQLite DB     |
+-------------------------+
```

The services are independently runnable processes and do not share a database or in-process state.

- Gateway database: `gateway.db`
- Account Service database: `accounts.db`
- Service-to-service communication: synchronous REST over HTTP
- Local orchestration: Docker Compose

## Features

- Idempotent event submission using unique `eventId` values.
- Out-of-order event tolerance: event lists are ordered by original `eventTimestamp`.
- Correct balance calculation: credits minus debits.
- Separate SQLite persistence for Gateway events and Account Service transactions.
- Request validation for required fields, event type, positive amount, and currency.
- Distributed trace propagation with the `X-Trace-ID` header.
- JSON structured logs containing service name, timestamp, level, trace ID, request metadata, and event/account identifiers.
- Health checks at `/health`.
- Prometheus-style request metrics at `/metrics`.
- Gateway resiliency with timeout, bounded retry with exponential backoff, and circuit breaker.
- Graceful degradation: Gateway event reads remain available if Account Service is down.
- Unit/API tests plus a Docker-based cross-service integration test.

## Quick start

### Prerequisites

- Docker Desktop with Docker Compose v2.
- Python 3.12 or newer for running automated tests locally.

### Start both services

From the repository root:

```bash
docker compose up --build
```

Open the interactive Swagger UIs:

- Gateway: http://localhost:8000/docs
- Account Service: http://localhost:8001/docs

Check service health:

```bash
curl http://localhost:8000/health
curl http://localhost:8001/health
```

Stop the services:

```bash
docker compose down
```

To reset local service databases:

```bash
docker compose down --volumes
```

## API usage

### Submit an event

Use Gateway Swagger UI at `http://localhost:8000/docs`, or run:

```bash
curl -i -X POST http://localhost:8000/events \
  -H "Content-Type: application/json" \
  -H "X-Trace-ID: demo-trace-001" \
  -d '{
    "eventId": "evt-001",
    "accountId": "acct-123",
    "type": "CREDIT",
    "amount": 150.00,
    "currency": "USD",
    "eventTimestamp": "2026-05-15T14:02:11Z",
    "metadata": {
      "source": "mainframe-batch",
      "batchId": "B-9042"
    }
  }'
```

Expected response: `201 Created`.

### Check the balance

```bash
curl http://localhost:8001/accounts/acct-123/balance
```

Expected:

```json
{
  "accountId": "acct-123",
  "currency": "USD",
  "balance": 150.0,
  "transactionCount": 1
}
```

### Verify idempotency

Submit the exact same event again.

- Gateway returns `200 OK`.
- Gateway does not create another event.
- Gateway does not call Account Service again.
- Account balance remains unchanged.

### List events chronologically

```bash
curl "http://localhost:8000/events?account=acct-123"
```

Results are sorted by `eventTimestamp`, not by arrival order.

## Running tests

### Account Service tests

```powershell
$env:PYTHONPATH = ".\account-service;.\shared"
python -m pytest account-service/tests -v
```

Expected: `9 passed`.

### Gateway tests

```powershell
$env:PYTHONPATH = ".\gateway;.\shared"
python -m pytest gateway/tests -v
```

Expected: `11 passed`.

### Cross-service integration test

Start Docker Compose first:

```bash
docker compose up --build -d
```

Then run:

```bash
python -m pytest integration-tests -v
```

Expected: `1 passed`.

Stop the stack afterward:

```bash
docker compose down
```

## Observability

### Trace propagation

Gateway creates a trace ID when clients do not provide one. If clients send `X-Trace-ID`, Gateway forwards the exact value to Account Service.

Both services:

- Return `X-Trace-ID` in response headers.
- Emit JSON structured logs containing `trace_id`.
- Include request path, method, status code, and duration in request logs.

Example:

```json
{
  "timestamp": "2026-05-15T14:02:11.000000+00:00",
  "level": "INFO",
  "service": "event-gateway",
  "message": "event accepted",
  "trace_id": "demo-trace-001",
  "event_id": "evt-001",
  "account_id": "acct-123"
}
```

### Health checks

| Service | Endpoint |
|---|---|
| Event Gateway | `GET http://localhost:8000/health` |
| Account Service | `GET http://localhost:8001/health` |

Each health endpoint validates local SQLite connectivity with `SELECT 1`.

### Metrics

| Service | Endpoint |
|---|---|
| Event Gateway | `GET http://localhost:8000/metrics` |
| Account Service | `GET http://localhost:8001/metrics` |

Metrics include request counts labeled by service, method, route, and response status.

## Resiliency design

Gateway protects its synchronous Account Service call with:

- Timeout: 1.5 seconds per downstream HTTP attempt.
- Retry: two total attempts for timeouts, network errors, and HTTP `502`, `503`, or `504`.
- Exponential backoff: 100 ms before the second attempt.
- Circuit breaker: opens after three consecutive failed downstream operations.
- Recovery: after 15 seconds, the breaker permits a probe request. A successful probe closes it; a failed probe opens it again.

### Graceful degradation

When Account Service is unavailable:

| Request | Gateway behavior |
|---|---|
| `POST /events` | Returns `503 Service Unavailable`; does not persist the event locally |
| `GET /events/{eventId}` | Continues working from Gateway’s local database |
| `GET /events?account={accountId}` | Continues working from Gateway’s local database |

## Design tradeoffs

This project follows the assignment’s synchronous REST and embedded-database constraints.

The Gateway writes its local event only after Account Service confirms transaction application. This avoids showing an accepted event in Gateway while the corresponding balance update failed.

A production financial ledger would typically extend this design with:

- Postgres or another durable multi-node database.
- An outbox/inbox pattern for reliable delivery and reconciliation.
- An asynchronous event broker such as Kafka.
- OpenTelemetry instrumentation with a collector and Jaeger/Tempo.
- Authentication, authorization, rate limiting, and audit controls.
- Multi-currency account rules and stronger accounting invariants.

## Project layout

```text
event-ledger/
├── account-service/       # Internal transaction and balance service
├── gateway/               # Public event ingestion and read API
├── shared/                # Trace ID and JSON logging helpers
├── integration-tests/     # Docker-based Gateway -> Account Service test
├── docker-compose.yml     # Starts both services
└── README.md
```

## Development workflow

1. Run all tests locally.
2. Start Docker Compose and verify both Swagger UIs.
3. Run the cross-service integration test.
4. Review changes with `git status` and `git diff --check`.
5. Commit focused changes locally.
6. Push only after the checks pass.