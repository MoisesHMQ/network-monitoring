from datetime import UTC, datetime, timedelta

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.aws.cloudwatch import CloudWatchCollectionError, collect_basic_metrics
from app.models.account import Account
from app.models.metric import Metric

DEFAULT_AWS_REGION = "us-east-1"


class MetricsCollectionError(Exception):
    """Raised when metric collection for an account fails."""


def collect_metrics_for_account(
    db: Session,
    *,
    account: Account,
    window_minutes: int = 10,
    region: str = DEFAULT_AWS_REGION,
) -> int:
    try:
        collected = collect_basic_metrics(
            role_arn=account.role_arn,
            external_id=account.external_id,
            region=region,
            window_minutes=window_minutes,
        )
    except CloudWatchCollectionError as exc:
        raise MetricsCollectionError(
            f"Failed collecting metrics for account {account.id}: {exc}"
        ) from exc

    if not collected:
        return 0

    db.add_all(
        [
            Metric(
                account_id=account.id,
                service=metric.service,
                metric_name=metric.metric_name,
                value=metric.value,
                timestamp=metric.timestamp,
            )
            for metric in collected
        ]
    )
    db.commit()
    return len(collected)


def collect_metrics_for_all_accounts(
    db: Session,
    *,
    window_minutes: int = 10,
    region: str = DEFAULT_AWS_REGION,
) -> dict[int, int]:
    accounts = db.scalars(select(Account).order_by(Account.id.asc())).all()
    collected_count_by_account: dict[int, int] = {}

    for account in accounts:
        try:
            collected_count_by_account[account.id] = collect_metrics_for_account(
                db,
                account=account,
                window_minutes=window_minutes,
                region=region,
            )
        except MetricsCollectionError:
            db.rollback()
            collected_count_by_account[account.id] = 0

    return collected_count_by_account


def list_metrics(
    db: Session,
    *,
    account_id: int | None = None,
    service: str | None = None,
    metric_name: str | None = None,
    minutes: int = 60,
    limit: int = 200,
) -> list[Metric]:
    since = datetime.now(tz=UTC) - timedelta(minutes=max(1, minutes))
    stmt = select(Metric).where(Metric.timestamp >= since).order_by(desc(Metric.timestamp)).limit(limit)

    if account_id is not None:
        stmt = stmt.where(Metric.account_id == account_id)
    if service:
        stmt = stmt.where(Metric.service == service)
    if metric_name:
        stmt = stmt.where(Metric.metric_name == metric_name)

    return db.scalars(stmt).all()


def build_dashboard_data(db: Session, *, minutes: int = 180, limit: int = 500) -> dict:
    metrics = list_metrics(db, minutes=minutes, limit=limit)
    latest_by_key: dict[tuple[int, str, str], Metric] = {}

    for metric in metrics:
        key = (metric.account_id, metric.service, metric.metric_name)
        if key not in latest_by_key:
            latest_by_key[key] = metric

    latest_metrics = [
        {
            "account_id": metric.account_id,
            "service": metric.service,
            "metric_name": metric.metric_name,
            "value": metric.value,
            "timestamp": metric.timestamp.isoformat(),
        }
        for metric in latest_by_key.values()
    ]

    timeline = [
        {
            "account_id": metric.account_id,
            "service": metric.service,
            "metric_name": metric.metric_name,
            "value": metric.value,
            "timestamp": metric.timestamp.isoformat(),
        }
        for metric in metrics
    ]

    return {
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "latest_metrics": latest_metrics,
        "timeline": timeline,
    }
