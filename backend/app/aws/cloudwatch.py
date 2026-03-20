from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from botocore.exceptions import BotoCoreError, ClientError

from app.aws.assume_role import AssumeRoleError, assume_role_session


class CloudWatchCollectionError(Exception):
    """Raised when CloudWatch metric collection fails."""


@dataclass(slots=True)
class CollectedMetric:
    service: str
    metric_name: str
    value: float
    timestamp: datetime


def collect_basic_metrics(
    *,
    role_arn: str,
    external_id: str | None,
    region: str,
    window_minutes: int = 10,
) -> list[CollectedMetric]:
    end_time = datetime.now(tz=UTC)
    start_time = end_time - timedelta(minutes=window_minutes)
    period = max(60, window_minutes * 60)

    try:
        session = assume_role_session(role_arn=role_arn, external_id=external_id, region=region)
        ec2_client = session.client("ec2", region_name=region)
        cloudwatch_client = session.client("cloudwatch", region_name=region)
    except AssumeRoleError as exc:
        raise CloudWatchCollectionError(f"Unable to assume role: {exc}") from exc
    except (ClientError, BotoCoreError) as exc:
        raise CloudWatchCollectionError(f"Unable to create AWS clients: {exc}") from exc

    instance_ids = _list_instance_ids(ec2_client)
    queries, metadata = _build_metric_queries(instance_ids=instance_ids, period=period)
    if not queries:
        return []

    results = _fetch_metric_data(
        cloudwatch_client=cloudwatch_client,
        start_time=start_time,
        end_time=end_time,
        queries=queries,
    )
    return _parse_results(results, metadata)


def _list_instance_ids(ec2_client) -> list[str]:
    instance_ids: list[str] = []
    paginator = ec2_client.get_paginator("describe_instances")
    for page in paginator.paginate():
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                instance_id = instance.get("InstanceId")
                if instance_id:
                    instance_ids.append(instance_id)
    return instance_ids


def _build_metric_queries(*, instance_ids: list[str], period: int) -> tuple[list[dict], dict[str, tuple[str, str]]]:
    queries: list[dict] = []
    metadata: dict[str, tuple[str, str]] = {}
    index = 1

    for instance_id in instance_ids:
        ec2_specs = (
            ("cpu_utilization", "CPUUtilization", "Average"),
            ("network_in", "NetworkIn", "Sum"),
            ("network_out", "NetworkOut", "Sum"),
        )

        for metric_name, cloudwatch_name, stat in ec2_specs:
            metric_id = f"m{index}"
            index += 1
            queries.append(
                {
                    "Id": metric_id,
                    "MetricStat": {
                        "Metric": {
                            "Namespace": "AWS/EC2",
                            "MetricName": cloudwatch_name,
                            "Dimensions": [{"Name": "InstanceId", "Value": instance_id}],
                        },
                        "Period": period,
                        "Stat": stat,
                    },
                    "ReturnData": True,
                }
            )
            metadata[metric_id] = ("ec2", f"{metric_name}:{instance_id}")

    api_specs = (
        ("api_requests", "Count", "Sum"),
        ("api_4xx_errors", "4XXError", "Sum"),
        ("api_5xx_errors", "5XXError", "Sum"),
        ("api_latency_ms", "Latency", "Average"),
    )
    for metric_name, cloudwatch_name, stat in api_specs:
        metric_id = f"m{index}"
        index += 1
        queries.append(
            {
                "Id": metric_id,
                "MetricStat": {
                    "Metric": {"Namespace": "AWS/ApiGateway", "MetricName": cloudwatch_name},
                    "Period": period,
                    "Stat": stat,
                },
                "ReturnData": True,
            }
        )
        metadata[metric_id] = ("apigateway", metric_name)

    return queries, metadata


def _fetch_metric_data(*, cloudwatch_client, start_time: datetime, end_time: datetime, queries: list[dict]) -> list[dict]:
    metric_results: list[dict] = []
    next_token: str | None = None

    while True:
        request: dict = {
            "StartTime": start_time,
            "EndTime": end_time,
            "MetricDataQueries": queries,
            "ScanBy": "TimestampDescending",
            "MaxDatapoints": 500,
        }
        if next_token:
            request["NextToken"] = next_token

        try:
            response = cloudwatch_client.get_metric_data(**request)
        except (ClientError, BotoCoreError) as exc:
            raise CloudWatchCollectionError(f"Unable to fetch CloudWatch metrics: {exc}") from exc

        metric_results.extend(response.get("MetricDataResults", []))
        next_token = response.get("NextToken")
        if not next_token:
            break

    return metric_results


def _parse_results(results: list[dict], metadata: dict[str, tuple[str, str]]) -> list[CollectedMetric]:
    metrics: list[CollectedMetric] = []
    for result in results:
        metric_id = result.get("Id")
        if not metric_id or metric_id not in metadata:
            continue

        latest_value, latest_timestamp = _latest_datapoint(
            timestamps=result.get("Timestamps", []),
            values=result.get("Values", []),
        )
        if latest_value is None or latest_timestamp is None:
            continue

        service, metric_name = metadata[metric_id]
        metrics.append(
            CollectedMetric(
                service=service,
                metric_name=metric_name,
                value=float(latest_value),
                timestamp=latest_timestamp,
            )
        )

    return metrics


def _latest_datapoint(*, timestamps: list[datetime], values: list[float]) -> tuple[float | None, datetime | None]:
    latest_timestamp: datetime | None = None
    latest_value: float | None = None

    for timestamp, value in zip(timestamps, values, strict=False):
        if latest_timestamp is None or timestamp > latest_timestamp:
            latest_timestamp = timestamp
            latest_value = float(value)

    return latest_value, latest_timestamp
