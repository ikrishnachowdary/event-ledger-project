from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Transaction
from app.schemas import (
    AccountResponse,
    ApplyTransactionRequest,
    ApplyTransactionResponse,
    BalanceResponse,
    TransactionResponse,
    TransactionType,
    decimal_to_minor_units,
    minor_units_to_decimal,
)

router = APIRouter(prefix="/accounts", tags=["accounts"])


def transaction_to_response(transaction: Transaction) -> TransactionResponse:
    return TransactionResponse(
        eventId=transaction.event_id,
        accountId=transaction.account_id,
        type=TransactionType(transaction.transaction_type),
        amount=minor_units_to_decimal(transaction.amount_minor),
        currency=transaction.currency,
        eventTimestamp=transaction.event_timestamp,
        metadata=transaction.metadata_json,
    )


def get_account_balance(
    db: Session,
    account_id: str,
) -> BalanceResponse:
    rows = db.execute(
        select(
            Transaction.transaction_type,
            Transaction.amount_minor,
            Transaction.currency,
        ).where(Transaction.account_id == account_id)
    ).all()

    signed_balance_minor = 0
    currencies: set[str] = set()

    for transaction_type, amount_minor, currency in rows:
        currencies.add(currency)

        if transaction_type == TransactionType.CREDIT.value:
            signed_balance_minor += amount_minor
        else:
            signed_balance_minor -= amount_minor

    currency = next(iter(currencies)) if len(currencies) == 1 else None

    return BalanceResponse(
        accountId=account_id,
        currency=currency,
        balance=minor_units_to_decimal(signed_balance_minor),
        transactionCount=len(rows),
    )


@router.post(
    "/{account_id}/transactions",
    response_model=ApplyTransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_transaction(
    account_id: str,
    payload: ApplyTransactionRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ApplyTransactionResponse:
    existing = db.scalar(
        select(Transaction).where(Transaction.event_id == payload.eventId)
    )

    if existing is not None:
        return ApplyTransactionResponse(
            transaction=transaction_to_response(existing),
            duplicate=True,
        )

    transaction = Transaction(
        event_id=payload.eventId,
        account_id=account_id,
        transaction_type=payload.type.value,
        amount_minor=decimal_to_minor_units(payload.amount),
        currency=payload.currency,
        event_timestamp=payload.eventTimestamp,
        metadata_json=payload.metadata,
    )

    db.add(transaction)
    db.commit()
    db.refresh(transaction)

    request.app.state.logger.info(
        "transaction applied",
        extra={
            "trace_id": request.state.trace_id,
            "extra_fields": {
                "event_id": transaction.event_id,
                "account_id": transaction.account_id,
                "transaction_type": transaction.transaction_type,
                "amount_minor": transaction.amount_minor,
            },
        },
    )

    return ApplyTransactionResponse(
        transaction=transaction_to_response(transaction),
        duplicate=False,
    )


@router.get(
    "/{account_id}/balance",
    response_model=BalanceResponse,
)
def get_balance(
    account_id: str,
    db: Session = Depends(get_db),
) -> BalanceResponse:
    return get_account_balance(db, account_id)


@router.get(
    "/{account_id}",
    response_model=AccountResponse,
)
def get_account(
    account_id: str,
    db: Session = Depends(get_db),
) -> AccountResponse:
    recent_transactions = db.scalars(
        select(Transaction)
        .where(Transaction.account_id == account_id)
        .order_by(Transaction.event_timestamp.desc(), Transaction.id.desc())
        .limit(10)
    ).all()

    return AccountResponse(
        accountId=account_id,
        balance=get_account_balance(db, account_id),
        recentTransactions=[
            transaction_to_response(transaction)
            for transaction in recent_transactions
        ],
    )