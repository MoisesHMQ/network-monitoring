from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.aws.logs import CloudWatchLogsError, search_logs
from app.models.account import Account

DEFAULT_LOGS_REGION = "us-east-1"


class LogSearchError(Exception):
    """Raised when logs cannot be searched on demand."""


def search_logs_on_demand(
    db: Session,
    *,
    service: str,
    account_id: int | None = None,
    region: str = DEFAULT_LOGS_REGION,
    minutes: int = 60,
    limit: int = 200,
    query: str | None = None,
    log_group: str | None = None,
) -> dict:
    account = _resolve_account(db, account_id=account_id)
    try:
        events = search_logs(
            role_arn=account.role_arn,
            external_id=account.external_id,
            service=service,
            region=region,
            minutes=minutes,
            limit=limit,
            query=query,
            log_group=log_group,
        )
    except CloudWatchLogsError as exc:
        raise LogSearchError(str(exc)) from exc

    return {
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "account_id": account.id,
        "service": service,
        "region": region,
        "minutes": minutes,
        "limit": limit,
        "query": query,
        "log_group": log_group,
        "count": len(events),
        "items": [
            {
                "log_group": event.log_group,
                "log_stream": event.log_stream,
                "timestamp": event.timestamp.isoformat(),
                "message": event.message,
            }
            for event in events
        ],
    }


def _resolve_account(db: Session, *, account_id: int | None) -> Account:
    if account_id is not None:
        account = db.scalar(select(Account).where(Account.id == account_id))
        if account is None:
            raise LogSearchError(f"Account {account_id} not found")
        return account

    accounts = db.scalars(select(Account).order_by(Account.id.asc())).all()
    if len(accounts) == 1:
        return accounts[0]
    if not accounts:
        raise LogSearchError("No accounts connected. Use POST /accounts/connect first.")
    raise LogSearchError("Multiple accounts found. Provide account_id in request.")
