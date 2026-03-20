from datetime import UTC, datetime, timedelta
from os import getenv

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.insight import Insight
from app.models.metric import Metric
from app.services.cost_service import CostAnalysisError, get_account_cost_snapshot

DEFAULT_INSIGHTS_LOOKBACK_MINUTES = 60


class InsightGenerationError(Exception):
    """Raised when insight generation fails for an account."""


def generate_insights_for_all_accounts(
    db: Session,
    *,
    lookback_minutes: int = DEFAULT_INSIGHTS_LOOKBACK_MINUTES,
) -> dict[int, int]:
    accounts = db.scalars(select(Account).order_by(Account.id.asc())).all()
    created_by_account: dict[int, int] = {}

    for account in accounts:
        try:
            created = generate_insights_for_account(
                db,
                account=account,
                lookback_minutes=lookback_minutes,
            )
            created_by_account[account.id] = len(created)
        except InsightGenerationError:
            db.rollback()
            created_by_account[account.id] = 0

    return created_by_account


def generate_insights_for_account(
    db: Session,
    *,
    account: Account,
    lookback_minutes: int = DEFAULT_INSIGHTS_LOOKBACK_MINUTES,
) -> list[Insight]:
    now = datetime.now(tz=UTC)
    since = now - timedelta(minutes=max(10, lookback_minutes))

    cpu_low_threshold = _env_float("INSIGHT_CPU_LOW_THRESHOLD", default=20.0, min_value=1.0, max_value=80.0)
    latency_high_threshold = _env_float(
        "INSIGHT_LATENCY_HIGH_THRESHOLD_MS",
        default=300.0,
        min_value=50.0,
        max_value=5000.0,
    )
    cost_daily_threshold = _env_float("INSIGHT_DAILY_COST_THRESHOLD_USD", default=50.0, min_value=1.0, max_value=5000.0)
    cost_spike_multiplier = _env_float("INSIGHT_COST_SPIKE_MULTIPLIER", default=1.5, min_value=1.1, max_value=10.0)
    dedup_minutes = int(_env_float("INSIGHT_DEDUP_MINUTES", default=120.0, min_value=30.0, max_value=1440.0))

    candidates: list[tuple[str, str, str]] = []
    cpu_candidate = _cpu_low_candidate(
        db,
        account_id=account.id,
        since=since,
        lookback_minutes=lookback_minutes,
        threshold=cpu_low_threshold,
    )
    if cpu_candidate:
        candidates.append(cpu_candidate)

    latency_candidate = _latency_high_candidate(
        db,
        account_id=account.id,
        since=since,
        lookback_minutes=lookback_minutes,
        threshold_ms=latency_high_threshold,
    )
    if latency_candidate:
        candidates.append(latency_candidate)

    cost_candidate = _cost_candidate(
        account=account,
        threshold_usd=cost_daily_threshold,
        spike_multiplier=cost_spike_multiplier,
    )
    if cost_candidate:
        candidates.append(cost_candidate)

    created: list[Insight] = []
    dedup_since = now - timedelta(minutes=dedup_minutes)
    try:
        for insight_type, description, impact in candidates:
            if _recent_insight_exists(
                db,
                account_id=account.id,
                insight_type=insight_type,
                since=dedup_since,
            ):
                continue

            insight = Insight(
                account_id=account.id,
                type=insight_type,
                description=description,
                impact=impact,
                created_at=now,
            )
            db.add(insight)
            created.append(insight)

        if created:
            db.commit()
            for insight in created:
                db.refresh(insight)
    except Exception as exc:
        db.rollback()
        raise InsightGenerationError(
            f"Failed generating insights for account {account.id}: {exc}"
        ) from exc

    return created


def list_insights(
    db: Session,
    *,
    account_id: int | None = None,
    insight_type: str | None = None,
    impact: str | None = None,
    minutes: int = 1440,
    limit: int = 200,
) -> list[Insight]:
    since = datetime.now(tz=UTC) - timedelta(minutes=max(1, minutes))
    stmt = select(Insight).where(Insight.created_at >= since).order_by(desc(Insight.created_at)).limit(limit)

    if account_id is not None:
        stmt = stmt.where(Insight.account_id == account_id)
    if insight_type:
        stmt = stmt.where(Insight.type == insight_type)
    if impact:
        stmt = stmt.where(Insight.impact == impact.lower())

    return db.scalars(stmt).all()


def _cpu_low_candidate(
    db: Session,
    *,
    account_id: int,
    since: datetime,
    lookback_minutes: int,
    threshold: float,
) -> tuple[str, str, str] | None:
    avg_cpu, samples = db.execute(
        select(func.avg(Metric.value), func.count(Metric.id)).where(
            Metric.account_id == account_id,
            Metric.service == "ec2",
            Metric.metric_name.like("cpu_utilization:%"),
            Metric.timestamp >= since,
        )
    ).one()

    if not samples or avg_cpu is None:
        return None
    if float(avg_cpu) >= threshold:
        return None

    description = (
        f"Average EC2 CPU utilization is low ({float(avg_cpu):.2f}%) in the last "
        f"{lookback_minutes} minutes. Evaluate right-sizing for this account."
    )
    return ("cpu_low", description[:500], "medium")


def _latency_high_candidate(
    db: Session,
    *,
    account_id: int,
    since: datetime,
    lookback_minutes: int,
    threshold_ms: float,
) -> tuple[str, str, str] | None:
    max_latency, avg_latency, samples = db.execute(
        select(func.max(Metric.value), func.avg(Metric.value), func.count(Metric.id)).where(
            Metric.account_id == account_id,
            Metric.service == "apigateway",
            Metric.metric_name == "api_latency_ms",
            Metric.timestamp >= since,
        )
    ).one()

    if not samples or max_latency is None or avg_latency is None:
        return None
    if float(max_latency) < threshold_ms:
        return None

    impact = "high" if float(max_latency) >= threshold_ms * 2 else "medium"
    description = (
        f"API latency is high in the last {lookback_minutes} minutes "
        f"(max {float(max_latency):.2f} ms, avg {float(avg_latency):.2f} ms). "
        "Investigate API performance and scaling."
    )
    return ("latency_high", description[:500], impact)


def _cost_candidate(
    *,
    account: Account,
    threshold_usd: float,
    spike_multiplier: float,
) -> tuple[str, str, str] | None:
    try:
        snapshot = get_account_cost_snapshot(account, days=7)
    except CostAnalysisError:
        return None
    if snapshot is None:
        return None

    latest = snapshot.latest_daily_cost_usd
    average = snapshot.avg_daily_cost_usd
    is_cost_high = latest >= threshold_usd
    is_spike = average > 0 and latest >= average * spike_multiplier
    if not (is_cost_high or is_spike):
        return None

    impact = "high" if latest >= max(threshold_usd * 2, average * 2) else "medium"
    description = (
        f"Daily cost on {snapshot.latest_day} reached USD {latest:.2f} "
        f"(7-day avg USD {average:.2f}, trend {snapshot.trend_percent:.1f}%). "
        "Review high-cost services and anomalies."
    )
    return ("cost_high", description[:500], impact)


def _recent_insight_exists(
    db: Session,
    *,
    account_id: int,
    insight_type: str,
    since: datetime,
) -> bool:
    existing_id = db.scalar(
        select(Insight.id)
        .where(
            Insight.account_id == account_id,
            Insight.type == insight_type,
            Insight.created_at >= since,
        )
        .limit(1)
    )
    return existing_id is not None


def _env_float(name: str, *, default: float, min_value: float, max_value: float) -> float:
    raw = getenv(name)
    if raw is None:
        return default
    try:
        parsed = float(raw)
    except ValueError:
        return default
    return min(max_value, max(min_value, parsed))
