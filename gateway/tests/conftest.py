from __future__ import annotations

from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import create_app


class FakeAccountServiceClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.error_to_raise: Exception | None = None

    def apply_transaction(
        self,
        *,
        account_id: str,
        payload: dict[str, Any],
        trace_id: str,
    ) -> dict[str, Any]:
        if self.error_to_raise is not None:
            raise self.error_to_raise

        call = {
            "account_id": account_id,
            "payload": payload,
            "trace_id": trace_id,
        }
        self.calls.append(call)

        return {
            "transaction": {
                **payload,
                "accountId": account_id,
            },
            "duplicate": False,
        }


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    Base.metadata.create_all(bind=engine)

    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def fake_account_client() -> FakeAccountServiceClient:
    return FakeAccountServiceClient()


@pytest.fixture()
def client(
    db_session: Session,
    fake_account_client: FakeAccountServiceClient,
) -> Generator[TestClient, None, None]:
    app = create_app()
    app.state.account_client = fake_account_client

    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()