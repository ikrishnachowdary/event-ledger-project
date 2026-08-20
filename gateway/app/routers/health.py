from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import SERVICE_NAME
from app.database import get_db
from app.metrics import metrics_response

router = APIRouter(tags=["operations"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))

    return {
        "service": SERVICE_NAME,
        "status": "ok",
        "database": "connected",
    }


@router.get("/metrics", include_in_schema=False)
def metrics():
    return metrics_response()