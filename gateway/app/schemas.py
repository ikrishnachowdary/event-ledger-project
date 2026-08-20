from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_serializer, field_validator

class EventType(StrEnum):
    CREDIT = "CREDIT"
    DEBIT = "DEBIT"


class EventCreateRequest(BaseModel):
    eventId: str = Field(min_length=1, max_length=128)
    accountId: str = Field(min_length=1, max_length=128)
    type: EventType
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: str = Field(min_length=3, max_length=3)
    eventTimestamp: datetime
    metadata: dict[str, Any] | None = None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        normalized = value.strip().upper()
        if len(normalized) != 3 or not normalized.isalpha():
            raise ValueError("currency must be a three-letter ISO-style code")
        return normalized


class EventResponse(BaseModel):
    eventId: str
    accountId: str
    type: EventType
    amount: Decimal
    currency: str
    eventTimestamp: datetime
    metadata: dict[str, Any] | None = None

    @field_serializer("amount")
    def serialize_amount(self, value: Decimal) -> float:
        return float(value)
    

class AccountTransactionRequest(BaseModel):
    eventId: str
    type: EventType
    amount: Decimal
    currency: str
    eventTimestamp: datetime
    metadata: dict[str, Any] | None = None
    
def decimal_to_minor_units(amount: Decimal) -> int:
    normalized = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(normalized * 100)


def minor_units_to_decimal(amount_minor: int) -> Decimal:
    return (Decimal(amount_minor) / Decimal(100)).quantize(Decimal("0.01"))