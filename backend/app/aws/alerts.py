import json
from datetime import UTC, datetime

from botocore.exceptions import BotoCoreError, ClientError

from app.aws.assume_role import AssumeRoleError, assume_role_session


class AwsAlertSetupError(Exception):
    """Raised when alert infrastructure setup fails."""


def setup_realtime_alert_infrastructure(
    *,
    role_arn: str,
    external_id: str | None,
    region: str,
    lambda_arn: str,
    cpu_threshold: float = 80.0,
    alarm_prefix: str = "network-monitoring",
) -> dict:
    try:
        session = assume_role_session(role_arn=role_arn, external_id=external_id, region=region)
        ec2_client = session.client("ec2", region_name=region)
        cloudwatch_client = session.client("cloudwatch", region_name=region)
        events_client = session.client("events", region_name=region)
        lambda_client = session.client("lambda", region_name=region)
    except AssumeRoleError as exc:
        raise AwsAlertSetupError(f"Unable to assume role: {exc}") from exc
    except (ClientError, BotoCoreError) as exc:
        raise AwsAlertSetupError(f"Unable to create AWS clients: {exc}") from exc

    instance_ids = _list_instance_ids(ec2_client)
    alarm_names = _put_cpu_alarms(
        cloudwatch_client=cloudwatch_client,
        instance_ids=instance_ids,
        cpu_threshold=cpu_threshold,
        alarm_prefix=alarm_prefix,
    )
    rule_name, rule_arn = _put_eventbridge_rule(
        events_client=events_client,
        alarm_prefix=alarm_prefix,
    )
    _put_eventbridge_target(
        events_client=events_client,
        rule_name=rule_name,
        lambda_arn=lambda_arn,
    )
    _allow_eventbridge_invoke_lambda(
        lambda_client=lambda_client,
        lambda_arn=lambda_arn,
        rule_arn=rule_arn,
        alarm_prefix=alarm_prefix,
    )

    return {
        "region": region,
        "instances_monitored": len(instance_ids),
        "alarms_created": alarm_names,
        "eventbridge_rule": rule_name,
        "lambda_target": lambda_arn,
        "configured_at": datetime.now(tz=UTC).isoformat(),
    }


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


def _put_cpu_alarms(
    *,
    cloudwatch_client,
    instance_ids: list[str],
    cpu_threshold: float,
    alarm_prefix: str,
) -> list[str]:
    alarm_names: list[str] = []
    for instance_id in instance_ids:
        alarm_name = f"{alarm_prefix}-ec2-cpu-high-{instance_id}"
        try:
            cloudwatch_client.put_metric_alarm(
                AlarmName=alarm_name,
                AlarmDescription="Network monitoring CPU high alarm",
                Namespace="AWS/EC2",
                MetricName="CPUUtilization",
                Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
                Statistic="Average",
                Period=300,
                EvaluationPeriods=2,
                Threshold=float(cpu_threshold),
                ComparisonOperator="GreaterThanThreshold",
                TreatMissingData="notBreaching",
            )
        except (ClientError, BotoCoreError) as exc:
            raise AwsAlertSetupError(f"Unable to create CloudWatch alarm {alarm_name}: {exc}") from exc
        alarm_names.append(alarm_name)
    return alarm_names


def _put_eventbridge_rule(*, events_client, alarm_prefix: str) -> tuple[str, str]:
    rule_name = f"{alarm_prefix}-alarm-events"
    pattern = {
        "source": ["aws.cloudwatch"],
        "detail-type": ["CloudWatch Alarm State Change"],
    }

    try:
        response = events_client.put_rule(
            Name=rule_name,
            EventPattern=json.dumps(pattern),
            State="ENABLED",
            Description="Forwards CloudWatch alarm state changes to Lambda",
        )
    except (ClientError, BotoCoreError) as exc:
        raise AwsAlertSetupError(f"Unable to create EventBridge rule {rule_name}: {exc}") from exc

    rule_arn = response.get("RuleArn")
    if not rule_arn:
        raise AwsAlertSetupError(f"EventBridge rule {rule_name} did not return an ARN")

    return rule_name, rule_arn


def _put_eventbridge_target(*, events_client, rule_name: str, lambda_arn: str) -> None:
    try:
        response = events_client.put_targets(
            Rule=rule_name,
            Targets=[{"Id": "lambda-alert-webhook-target", "Arn": lambda_arn}],
        )
    except (ClientError, BotoCoreError) as exc:
        raise AwsAlertSetupError(f"Unable to add Lambda target to EventBridge rule {rule_name}: {exc}") from exc

    failed_count = int(response.get("FailedEntryCount", 0))
    if failed_count > 0:
        raise AwsAlertSetupError(
            f"Failed to attach {failed_count} EventBridge target(s) to rule {rule_name}"
        )


def _allow_eventbridge_invoke_lambda(
    *,
    lambda_client,
    lambda_arn: str,
    rule_arn: str,
    alarm_prefix: str,
) -> None:
    statement_id = f"{alarm_prefix}-eventbridge-invoke"
    function_name = lambda_arn
    try:
        lambda_client.add_permission(
            FunctionName=function_name,
            StatementId=statement_id,
            Action="lambda:InvokeFunction",
            Principal="events.amazonaws.com",
            SourceArn=rule_arn,
        )
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code", "")
        if error_code != "ResourceConflictException":
            raise AwsAlertSetupError(f"Unable to grant Lambda invoke permission: {exc}") from exc
    except BotoCoreError as exc:
        raise AwsAlertSetupError(f"Unable to grant Lambda invoke permission: {exc}") from exc
