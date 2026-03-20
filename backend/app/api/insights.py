from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.insight_service import (
    generate_insights_for_all_accounts,
    list_insights,
)

router = APIRouter(prefix="/insights", tags=["insights"])


@router.post("/generate")
def generate_insights_now(
    lookback_minutes: int = Query(default=60, ge=10, le=240),
    db: Session = Depends(get_db),
) -> dict:
    counts = generate_insights_for_all_accounts(
        db,
        lookback_minutes=lookback_minutes,
    )
    return {
        "lookback_minutes": lookback_minutes,
        "generated_by_account": counts,
        "total_insights": sum(counts.values()),
    }


@router.get("")
def get_insights(
    account_id: int | None = Query(default=None),
    insight_type: str | None = Query(default=None),
    impact: str | None = Query(default=None),
    minutes: int = Query(default=1440, ge=1, le=10080),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    insights = list_insights(
        db,
        account_id=account_id,
        insight_type=insight_type,
        impact=impact,
        minutes=minutes,
        limit=limit,
    )

    return {
        "items": [
            {
                "id": insight.id,
                "account_id": insight.account_id,
                "type": insight.type,
                "description": insight.description,
                "impact": insight.impact,
                "created_at": insight.created_at.isoformat(),
            }
            for insight in insights
        ]
    }
