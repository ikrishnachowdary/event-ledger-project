from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.account_client import (
    AccountServiceClient,
    AccountServiceUnavailableError,
)
from app.circuit_breaker import CircuitOpenError
from app.database import get_db
from app.models import Event
from app.schemas import (
    AccountTransactionRequest,
    EventCreateRequest,
    EventResponse,
    EventType,
    decimal_to_minor_units,
    minor_units_to_decimal,
)

router = APIRouter(prefix="/events", tags=["events"])


def event_to_response(event: Event) -> EventResponse:
    return EventResponse(
        eventId=event.event_id,
        accountId=event.account_id,
        type=EventType(event.event_type),
        amount=minor_units_to_decimal(event.amount_minor),
        currency=event.currency,
        eventTimestamp=event.event_timestamp,
        metadata=event.metadata_json,
    )


@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_200_OK: {
            "description": "Duplicate event; original event returned.",
            "model": EventResponse,
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Account Service is unavailable.",
        },
    },
)
def create_event(
    payload: EventCreateRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> EventResponse:
    existing = db.scalar(
        select(Event).where(Event.event_id == payload.eventId)
    )

    if existing is not None:
        response.status_code = status.HTTP_200_OK

        request.app.state.logger.info(
            "duplicate event received",
            extra={
                "trace_id": request.state.trace_id,
                "extra_fields": {
                    "event_id": existing.event_id,
                    "account_id": existing.account_id,
                },
            },
        )

        return event_to_response(existing)

    account_payload = AccountTransactionRequest(
        eventId=payload.eventId,
        type=payload.type,
        amount=payload.amount,
        currency=payload.currency,
        eventTimestamp=payload.eventTimestamp,
        metadata=payload.metadata,
    ).model_dump(mode="json")

    try:
        request.app.state.account_client.apply_transaction(
            account_id=payload.accountId,
            payload=account_payload,
            trace_id=request.state.trace_id,
        )
    except (AccountServiceUnavailableError, CircuitOpenError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Account Service is currently unavailable. Please retry later.",
        ) from error

    event = Event(
        event_id=payload.eventId,
        account_id=payload.accountId,
        event_type=payload.type.value,
        amount_minor=decimal_to_minor_units(payload.amount),
        currency=payload.currency,
        event_timestamp=payload.eventTimestamp,
        metadata_json=payload.metadata,
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    request.app.state.logger.info(
        "event accepted",
        extra={
            "trace_id": request.state.trace_id,
            "extra_fields": {
                "event_id": event.event_id,
                "account_id": event.account_id,
            },
        },
    )

    return event_to_response(event)


@router.get(
    "/{event_id}",
    response_model=EventResponse,
)
def get_event(
    event_id: str,
    db: Session = Depends(get_db),
) -> EventResponse:
    event = db.scalar(
        select(Event).where(Event.event_id == event_id)
    )

    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Event '{event_id}' was not found.",
        )

    return event_to_response(event)


@router.get(
    "",
    response_model=list[EventResponse],
)
def list_events(
    account: str,
    db: Session = Depends(get_db),
) -> list[EventResponse]:
    events = db.scalars(
        select(Event)
        .where(Event.account_id == account)
        .order_by(Event.event_timestamp.asc(), Event.id.asc())
    ).all()

    return [event_to_response(event) for event in events]