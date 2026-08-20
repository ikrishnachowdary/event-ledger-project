from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.account_client import AccountServiceClient
from app.circuit_breaker import CircuitBreaker
from app.config import (
    CIRCUIT_BREAKER_FAILURE_THRESHOLD,
    CIRCUIT_BREAKER_RECOVERY_SECONDS,
    SERVICE_NAME,
)
from app.database import Base, engine
from app.middleware import TraceAndLoggingMiddleware
from app.routers import events, health
from event_ledger_common.logging import configure_json_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Event Ledger Gateway",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.state.logger = configure_json_logging(SERVICE_NAME)

    circuit_breaker = CircuitBreaker(
        failure_threshold=CIRCUIT_BREAKER_FAILURE_THRESHOLD,
        recovery_timeout_seconds=CIRCUIT_BREAKER_RECOVERY_SECONDS,
    )

    app.state.account_client = AccountServiceClient(
        circuit_breaker=circuit_breaker,
        logger=app.state.logger,
    )

    app.add_middleware(
        TraceAndLoggingMiddleware,
        logger=app.state.logger,
    )

    app.include_router(events.router)
    app.include_router(health.router)

    return app


app = create_app()