from __future__ import annotations

from fastapi import FastAPI

from app.config import SERVICE_NAME
from app.database import Base, engine
from app.middleware import TraceAndLoggingMiddleware
from app.routers import accounts, health
from event_ledger_common.logging import configure_json_logging


def create_app() -> FastAPI:
    app = FastAPI(
        title="Event Ledger Account Service",
        version="0.1.0",
    )

    app.state.logger = configure_json_logging(SERVICE_NAME)

    app.add_middleware(
        TraceAndLoggingMiddleware,
        logger=app.state.logger,
    )

    @app.on_event("startup")
    def create_tables() -> None:
        Base.metadata.create_all(bind=engine)

    app.include_router(accounts.router)
    app.include_router(health.router)

    return app


app = create_app()