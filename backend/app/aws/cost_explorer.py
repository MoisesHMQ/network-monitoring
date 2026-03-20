from dataclasses import dataclass
from datetime import date, timedelta

from botocore.exceptions import BotoCoreError, ClientError

from app.aws.assume_role import AssumeRoleError, assume_role_session


class CostExplorerError(Exception):
    """Raised when AWS Cost Explorer data cannot be collected."""


@dataclass(slots=True)
class DailyCost:
    day: date
    amount_usd: float


@dataclass(slots=True)
class DailyServiceCost:
    day: date
    service: str
    amount_usd: float


def collect_daily_costs(
    *,
    role_arn: str,
    external_id: str | None,
    linked_account_id: str | None,
    days: int = 7,
) -> list[DailyCost]:
    clamped_days = min(30, max(2, days))
    end_day = date.today()
    start_day = end_day - timedelta(days=clamped_days)

    try:
        session = assume_role_session(role_arn=role_arn, external_id=external_id, region="us-east-1")
        ce_client = session.client("ce", region_name="us-east-1")
    except AssumeRoleError as exc:
        raise CostExplorerError(f"Unable to assume role for Cost Explorer: {exc}") from exc
    except (ClientError, BotoCoreError) as exc:
        raise CostExplorerError(f"Unable to create Cost Explorer client: {exc}") from exc

    request: dict = {
        "TimePeriod": {
            "Start": start_day.isoformat(),
            "End": end_day.isoformat(),
        },
        "Granularity": "DAILY",
        "Metrics": ["UnblendedCost"],
    }
    if linked_account_id:
        request["Filter"] = {
            "Dimensions": {
                "Key": "LINKED_ACCOUNT",
                "Values": [linked_account_id],
            }
        }

    try:
        response = ce_client.get_cost_and_usage(**request)
    except (ClientError, BotoCoreError) as exc:
        raise CostExplorerError(f"Unable to fetch Cost Explorer costs: {exc}") from exc

    costs: list[DailyCost] = []
    for item in response.get("ResultsByTime", []):
        period = item.get("TimePeriod", {})
        day_str = period.get("Start")
        if not isinstance(day_str, str):
            continue

        unblended = item.get("Total", {}).get("UnblendedCost", {})
        amount_raw = unblended.get("Amount")
        unit = str(unblended.get("Unit", "USD"))
        if unit != "USD":
            continue

        try:
            amount = float(amount_raw)
            day_value = date.fromisoformat(day_str)
        except (TypeError, ValueError):
            continue

        costs.append(DailyCost(day=day_value, amount_usd=amount))

    return costs


def collect_daily_costs_by_service(
    *,
    role_arn: str,
    external_id: str | None,
    linked_account_id: str | None,
    days: int = 7,
) -> list[DailyServiceCost]:
    clamped_days = min(30, max(1, days))
    end_day = date.today()
    start_day = end_day - timedelta(days=clamped_days)

    try:
        session = assume_role_session(role_arn=role_arn, external_id=external_id, region="us-east-1")
        ce_client = session.client("ce", region_name="us-east-1")
    except AssumeRoleError as exc:
        raise CostExplorerError(f"Unable to assume role for Cost Explorer: {exc}") from exc
    except (ClientError, BotoCoreError) as exc:
        raise CostExplorerError(f"Unable to create Cost Explorer client: {exc}") from exc

    request: dict = {
        "TimePeriod": {
            "Start": start_day.isoformat(),
            "End": end_day.isoformat(),
        },
        "Granularity": "DAILY",
        "Metrics": ["UnblendedCost"],
        "GroupBy": [{"Type": "DIMENSION", "Key": "SERVICE"}],
    }
    if linked_account_id:
        request["Filter"] = {
            "Dimensions": {
                "Key": "LINKED_ACCOUNT",
                "Values": [linked_account_id],
            }
        }

    try:
        response = ce_client.get_cost_and_usage(**request)
    except (ClientError, BotoCoreError) as exc:
        raise CostExplorerError(f"Unable to fetch Cost Explorer costs by service: {exc}") from exc

    costs: list[DailyServiceCost] = []
    for item in response.get("ResultsByTime", []):
        period = item.get("TimePeriod", {})
        day_str = period.get("Start")
        if not isinstance(day_str, str):
            continue

        try:
            day_value = date.fromisoformat(day_str)
        except ValueError:
            continue

        for group in item.get("Groups", []):
            keys = group.get("Keys", [])
            service = str(keys[0]) if keys else "Other"
            metric = group.get("Metrics", {}).get("UnblendedCost", {})
            amount_raw = metric.get("Amount")
            unit = str(metric.get("Unit", "USD"))
            if unit != "USD":
                continue

            try:
                amount = float(amount_raw)
            except (TypeError, ValueError):
                continue

            costs.append(
                DailyServiceCost(
                    day=day_value,
                    service=service[:120],
                    amount_usd=amount,
                )
            )

    return costs
