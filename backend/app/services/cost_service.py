from datetime import UTC, date, datetime, timedelta
import re
from dataclasses import dataclass

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.aws.cost_explorer import (
    CostExplorerError,
    collect_daily_costs,
    collect_daily_costs_by_service,
)
from app.models.account import Account
from app.models.cost import Cost

_ACCOUNT_ID_PATTERN = re.compile(r"^arn:aws:iam::(?P<account_id>\d{12}):")


class CostAnalysisError(Exception):
    """Raised when cost analysis for an account cannot be completed."""


@dataclass(slots=True)
class AccountCostSnapshot:
    latest_day: str
    latest_daily_cost_usd: float
    avg_daily_cost_usd: float
    trend_percent: float


def collect_daily_costs_for_all_accounts(db: Session, *, days: int = 2) -> dict[int, int]:
    accounts = db.scalars(select(Account).order_by(Account.id.asc())).all()
    collected_count_by_account: dict[int, int] = {}

    for account in accounts:
        try:
            collected_count_by_account[account.id] = collect_daily_costs_for_account(
                db,
                account=account,
                days=days,
            )
        except CostAnalysisError:
            db.rollback()
            collected_count_by_account[account.id] = 0

    return collected_count_by_account


def collect_daily_costs_for_account(
    db: Session,
    *,
    account: Account,
    days: int = 2,
) -> int:
    linked_account_id = _extract_account_id(account.role_arn)
    try:
        service_costs = collect_daily_costs_by_service(
            role_arn=account.role_arn,
            external_id=account.external_id,
            linked_account_id=linked_account_id,
            days=days,
        )
    except CostExplorerError as exc:
        raise CostAnalysisError(str(exc)) from exc

    if not service_costs:
        return 0

    saved_count = 0
    for item in service_costs:
        existing = db.scalar(
            select(Cost).where(
                Cost.account_id == account.id,
                Cost.service == item.service,
                Cost.date == item.day,
            )
        )
        if existing is None:
            db.add(
                Cost(
                    account_id=account.id,
                    service=item.service,
                    amount=item.amount_usd,
                    date=item.day,
                )
            )
            saved_count += 1
            continue

        if existing.amount != item.amount_usd:
            existing.amount = item.amount_usd
        saved_count += 1

    db.commit()
    return saved_count


def list_costs(
    db: Session,
    *,
    account_id: int | None = None,
    service: str | None = None,
    days: int = 30,
    limit: int = 1000,
) -> list[Cost]:
    since = date.today() - timedelta(days=max(1, days) - 1)
    stmt = select(Cost).where(Cost.date >= since).order_by(desc(Cost.date), desc(Cost.amount)).limit(limit)

    if account_id is not None:
        stmt = stmt.where(Cost.account_id == account_id)
    if service:
        stmt = stmt.where(Cost.service == service)

    return db.scalars(stmt).all()


def build_costs_dashboard(
    db: Session,
    *,
    days: int = 30,
    limit: int = 3000,
) -> dict:
    costs = list_costs(db, days=days, limit=limit)
    daily_totals: dict[str, float] = {}
    service_totals: dict[str, float] = {}
    account_totals: dict[int, float] = {}

    for cost in costs:
        day_key = cost.date.isoformat()
        daily_totals[day_key] = daily_totals.get(day_key, 0.0) + cost.amount
        service_totals[cost.service] = service_totals.get(cost.service, 0.0) + cost.amount
        account_totals[cost.account_id] = account_totals.get(cost.account_id, 0.0) + cost.amount

    return {
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "currency": "USD",
        "daily_totals": [
            {"date": day, "amount": amount}
            for day, amount in sorted(daily_totals.items(), reverse=True)
        ],
        "top_services": [
            {"service": service_name, "amount": amount}
            for service_name, amount in sorted(
                service_totals.items(),
                key=lambda item: item[1],
                reverse=True,
            )[:10]
        ],
        "totals_by_account": [
            {"account_id": account, "amount": amount}
            for account, amount in sorted(
                account_totals.items(),
                key=lambda item: item[1],
                reverse=True,
            )
        ],
        "items": [
            {
                "id": cost.id,
                "account_id": cost.account_id,
                "service": cost.service,
                "amount": cost.amount,
                "date": cost.date.isoformat(),
            }
            for cost in costs
        ],
    }


def get_account_cost_snapshot(account: Account, *, days: int = 7) -> AccountCostSnapshot | None:
    linked_account_id = _extract_account_id(account.role_arn)
    try:
        daily_costs = collect_daily_costs(
            role_arn=account.role_arn,
            external_id=account.external_id,
            linked_account_id=linked_account_id,
            days=days,
        )
    except CostExplorerError as exc:
        raise CostAnalysisError(str(exc)) from exc

    if not daily_costs:
        return None

    ordered = sorted(daily_costs, key=lambda item: item.day)
    latest = ordered[-1]
    avg = sum(item.amount_usd for item in ordered) / len(ordered)
    trend_percent = ((latest.amount_usd - avg) / avg * 100.0) if avg > 0 else 0.0
    return AccountCostSnapshot(
        latest_day=latest.day.isoformat(),
        latest_daily_cost_usd=latest.amount_usd,
        avg_daily_cost_usd=avg,
        trend_percent=trend_percent,
    )


def _extract_account_id(role_arn: str) -> str | None:
    match = _ACCOUNT_ID_PATTERN.match(role_arn)
    if not match:
        return None
    return match.group("account_id")
