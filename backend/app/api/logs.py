from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.log_service import LogSearchError, search_logs_on_demand

router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("")
def get_logs(
    service: str = Query(..., min_length=1, max_length=80),
    account_id: int | None = Query(default=None, gt=0),
    region: str = Query(default="us-east-1", min_length=1, max_length=30),
    minutes: int = Query(default=60, ge=1, le=1440),
    limit: int = Query(default=200, ge=1, le=1000),
    query: str | None = Query(default=None, max_length=200),
    log_group: str | None = Query(default=None, max_length=512),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return search_logs_on_demand(
            db,
            service=service,
            account_id=account_id,
            region=region,
            minutes=minutes,
            limit=limit,
            query=query,
            log_group=log_group,
        )
    except LogSearchError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
