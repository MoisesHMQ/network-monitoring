import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.aws.alerts import AwsAlertSetupError, setup_realtime_alert_infrastructure
from app.models.account import Account
from app.models.alert import Alert

DEFAULT_ALERTS_REGION = "us-east-1"


class AlertError(Exception):
    """Base exception for alert workflow errors."""


class AlertIngestError(AlertError):
    """Raised when a webhook payload cannot be ingested."""


class AlertSetupError(AlertError):
    """Raised when AWS real-time alert setup fails."""


def ingest_alert_webhook(db: Session, payload: dict[str, Any]) -> Alert:
    account_id = _resolve_account_id(db, payload)
    if account_id is None:
        raise AlertIngestError(
            "Unable to resolve account_id from webhook payload. "
            "Send account_id or an AWS account that matches an onboarded role_arn."
        )

    alert_type = _parse_alert_type(payload)
    severity = _parse_alert_severity(payload)
    message = _parse_alert_message(payload)
    created_at = _parse_alert_timestamp(payload)
    return _create_alert(
        db,
        account_id=account_id,
        alert_type=alert_type,
        severity=severity,
        message=message,
        created_at=created_at,
    )


def setup_realtime_alerts(
    db: Session,
    *,
    account_id: int,
    lambda_arn: str,
    region: str = DEFAULT_ALERTS_REGION,
    cpu_threshold: float = 80.0,
) -> dict[str, Any]:
    account = db.scalar(select(Account).where(Account.id == account_id))
    if account is None:
        raise AlertSetupError(f"Account {account_id} not found")

    alarm_prefix = f"network-monitoring-a{account.id}"
    try:
        result = setup_realtime_alert_infrastructure(
            role_arn=account.role_arn,
            external_id=account.external_id,
            region=region,
            lambda_arn=lambda_arn,
            cpu_threshold=cpu_threshold,
            alarm_prefix=alarm_prefix,
        )
    except AwsAlertSetupError as exc:
        raise AlertSetupError(str(exc)) from exc

    result["account_id"] = account.id
    result["account_name"] = account.account_name
    return result


def list_alerts(
    db: Session,
    *,
    account_id: int | None = None,
    severity: str | None = None,
    minutes: int = 1440,
    limit: int = 200,
) -> list[Alert]:
    since = datetime.now(tz=UTC) - timedelta(minutes=max(1, minutes))
    stmt = select(Alert).where(Alert.created_at >= since).order_by(desc(Alert.created_at)).limit(limit)
    if account_id is not None:
        stmt = stmt.where(Alert.account_id == account_id)
    if severity:
        stmt = stmt.where(Alert.severity == severity.lower())
    return db.scalars(stmt).all()


def build_alerts_dashboard(
    db: Session,
    *,
    minutes: int = 1440,
    limit: int = 300,
) -> dict[str, Any]:
    alerts = list_alerts(db, minutes=minutes, limit=limit)
    severity_counts = {"critical": 0, "warning": 0, "info": 0}
    for alert in alerts:
        normalized = alert.severity.lower()
        if normalized not in severity_counts:
            severity_counts[normalized] = 0
        severity_counts[normalized] += 1

    return {
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "counts": severity_counts,
        "items": [
            {
                "id": alert.id,
                "account_id": alert.account_id,
                "type": alert.type,
                "severity": alert.severity,
                "message": alert.message,
                "created_at": alert.created_at.isoformat(),
            }
            for alert in alerts
        ],
    }


def _create_alert(
    db: Session,
    *,
    account_id: int,
    alert_type: str,
    severity: str,
    message: str,
    created_at: datetime | None = None,
) -> Alert:
    alert = Alert(
        account_id=account_id,
        type=alert_type,
        severity=severity,
        message=message,
        created_at=created_at or datetime.now(tz=UTC),
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def _resolve_account_id(db: Session, payload: dict[str, Any]) -> int | None:
    raw_account_id = payload.get("account_id")
    if raw_account_id is not None:
        try:
            account_id = int(raw_account_id)
        except (TypeError, ValueError):
            return None
        account = db.scalar(select(Account).where(Account.id == account_id))
        return account.id if account else None

    aws_account = payload.get("account")
    if aws_account:
        account = db.scalar(
            select(Account).where(Account.role_arn.like(f"%::{aws_account}:%")).limit(1)
        )
        if account:
            return account.id

    accounts = db.scalars(select(Account).order_by(Account.id.asc())).all()
    if len(accounts) == 1:
        return accounts[0].id
    return None


def _parse_alert_type(payload: dict[str, Any]) -> str:
    explicit = payload.get("type")
    if explicit:
        return str(explicit)

    detail_type = payload.get("detail-type")
    if detail_type == "CloudWatch Alarm State Change":
        return "cloudwatch_alarm"
    source = payload.get("source")
    if source:
        return str(source)
    return "webhook_event"


def _parse_alert_severity(payload: dict[str, Any]) -> str:
    explicit = payload.get("severity")
    if explicit:
        return str(explicit).lower()

    state_value = (
        payload.get("detail", {})
        .get("state", {})
        .get("value")
    )
    if isinstance(state_value, str):
        normalized = state_value.upper()
        if normalized == "ALARM":
            return "critical"
        if normalized == "INSUFFICIENT_DATA":
            return "warning"
        if normalized == "OK":
            return "info"
    return "warning"


def _parse_alert_message(payload: dict[str, Any]) -> str:
    explicit = payload.get("message")
    if explicit:
        return str(explicit)

    detail = payload.get("detail", {})
    alarm_name = detail.get("alarmName")
    state_reason = detail.get("state", {}).get("reason")
    if alarm_name and state_reason:
        return f"{alarm_name}: {state_reason}"
    if alarm_name:
        return f"{alarm_name}: state changed"

    compact = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
    return compact[:500]


def _parse_alert_timestamp(payload: dict[str, Any]) -> datetime | None:
    raw_timestamp = payload.get("created_at") or payload.get("time")
    if not isinstance(raw_timestamp, str):
        return None

    normalized = raw_timestamp.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed
