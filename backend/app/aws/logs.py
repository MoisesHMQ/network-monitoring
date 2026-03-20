from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from botocore.exceptions import BotoCoreError, ClientError

from app.aws.assume_role import AssumeRoleError, assume_role_session

DEFAULT_LOGS_REGION = "us-east-1"

_SERVICE_PREFIX_MAP = {
    "lambda": "/aws/lambda/",
    "apigateway": "API-Gateway-Execution-Logs_",
    "api-gateway": "API-Gateway-Execution-Logs_",
    "ecs": "/aws/ecs/",
    "eks": "/aws/containerinsights/",
    "rds": "/aws/rds/",
    "vpc": "/aws/vpc/",
}


class CloudWatchLogsError(Exception):
    """Raised when CloudWatch Logs request fails."""


@dataclass(slots=True)
class LogEventItem:
    log_group: str
    log_stream: str
    timestamp: datetime
    message: str


def search_logs(
    *,
    role_arn: str,
    external_id: str | None,
    service: str,
    region: str = DEFAULT_LOGS_REGION,
    minutes: int = 60,
    limit: int = 200,
    query: str | None = None,
    log_group: str | None = None,
) -> list[LogEventItem]:
    start_time = datetime.now(tz=UTC) - timedelta(minutes=max(1, minutes))
    start_ms = int(start_time.timestamp() * 1000)
    clamped_limit = min(1000, max(1, limit))

    try:
        session = assume_role_session(role_arn=role_arn, external_id=external_id, region=region)
        logs_client = session.client("logs", region_name=region)
    except AssumeRoleError as exc:
        raise CloudWatchLogsError(f"Unable to assume role for CloudWatch Logs: {exc}") from exc
    except (ClientError, BotoCoreError) as exc:
        raise CloudWatchLogsError(f"Unable to create CloudWatch Logs client: {exc}") from exc

    groups = [log_group] if log_group else _list_relevant_log_groups(logs_client, service=service)
    if not groups:
        return []

    max_groups = min(20, len(groups))
    per_group_limit = max(1, min(200, (clamped_limit // max_groups) + 1))
    results: list[LogEventItem] = []
    for group_name in groups[:max_groups]:
        results.extend(
            _search_group_events(
                logs_client,
                log_group=group_name,
                start_ms=start_ms,
                query=query,
                limit=per_group_limit,
            )
        )
        if len(results) >= clamped_limit * 2:
            break

    results.sort(key=lambda item: item.timestamp, reverse=True)
    return results[:clamped_limit]


def _list_relevant_log_groups(logs_client, *, service: str) -> list[str]:
    service_key = service.strip().lower()
    prefix = _SERVICE_PREFIX_MAP.get(service_key)
    token: str | None = None
    groups: list[str] = []

    while True:
        request: dict = {"limit": 50}
        if token:
            request["nextToken"] = token
        if prefix:
            request["logGroupNamePrefix"] = prefix

        try:
            response = logs_client.describe_log_groups(**request)
        except (ClientError, BotoCoreError) as exc:
            raise CloudWatchLogsError(f"Unable to list log groups: {exc}") from exc

        for group in response.get("logGroups", []):
            name = group.get("logGroupName")
            if not isinstance(name, str):
                continue
            if service_key in name.lower():
                groups.append(name)
            elif prefix and name.startswith(prefix):
                groups.append(name)

        token = response.get("nextToken")
        if not token:
            break
        if len(groups) >= 100:
            break

    # If no match and service is likely a prefix itself, do one targeted pass.
    if not groups and service_key and not prefix:
        try:
            response = logs_client.describe_log_groups(logGroupNamePrefix=service, limit=50)
        except (ClientError, BotoCoreError) as exc:
            raise CloudWatchLogsError(f"Unable to list log groups for prefix '{service}': {exc}") from exc
        for group in response.get("logGroups", []):
            name = group.get("logGroupName")
            if isinstance(name, str):
                groups.append(name)

    return groups


def _search_group_events(
    logs_client,
    *,
    log_group: str,
    start_ms: int,
    query: str | None,
    limit: int,
) -> list[LogEventItem]:
    token: str | None = None
    events: list[LogEventItem] = []
    safe_pattern = (query or "").strip()
    max_pages = 5
    pages_read = 0

    while True:
        request: dict = {
            "logGroupName": log_group,
            "startTime": start_ms,
            "limit": limit,
        }
        if safe_pattern:
            request["filterPattern"] = safe_pattern
        if token:
            request["nextToken"] = token

        try:
            response = logs_client.filter_log_events(**request)
        except logs_client.exceptions.ResourceNotFoundException:
            return []
        except (ClientError, BotoCoreError) as exc:
            raise CloudWatchLogsError(f"Unable to query log events in '{log_group}': {exc}") from exc

        for event in response.get("events", []):
            ts_raw = event.get("timestamp")
            if not isinstance(ts_raw, (int, float)):
                continue
            timestamp = datetime.fromtimestamp(ts_raw / 1000, tz=UTC)
            events.append(
                LogEventItem(
                    log_group=log_group,
                    log_stream=str(event.get("logStreamName", "")),
                    timestamp=timestamp,
                    message=str(event.get("message", ""))[:5000],
                )
            )
            if len(events) >= limit:
                return events

        pages_read += 1
        token = response.get("nextToken")
        if not token or pages_read >= max_pages:
            break

    return events
