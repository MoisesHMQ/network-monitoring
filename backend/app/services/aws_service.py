from datetime import datetime

from sqlalchemy.orm import Session

from app.aws.assume_role import AssumeRoleError, assume_role_session
from app.repositories.account_repository import create_account
from app.schemas.account import AccountConnectRequest, InstanceSummary


class AwsConnectionError(Exception):
    """Raised when AWS account connection fails."""


def list_ec2_instances(*, role_arn: str, external_id: str | None, region: str) -> list[InstanceSummary]:
    try:
        session = assume_role_session(role_arn=role_arn, external_id=external_id, region=region)
        ec2_client = session.client("ec2", region_name=region)
        paginator = ec2_client.get_paginator("describe_instances")

        instances: list[InstanceSummary] = []
        for page in paginator.paginate():
            for reservation in page.get("Reservations", []):
                for instance in reservation.get("Instances", []):
                    instances.append(
                        InstanceSummary(
                            instance_id=instance.get("InstanceId", ""),
                            instance_type=instance.get("InstanceType", "unknown"),
                            state=instance.get("State", {}).get("Name", "unknown"),
                            availability_zone=instance.get("Placement", {}).get("AvailabilityZone"),
                        )
                    )
        return instances
    except AssumeRoleError as exc:
        raise AwsConnectionError(f"Failed to assume role: {exc}") from exc
    except Exception as exc:
        raise AwsConnectionError(f"Failed to list EC2 instances: {exc}") from exc


def connect_account(
    db: Session, payload: AccountConnectRequest
) -> tuple[int, str, str, list[InstanceSummary], datetime]:
    instances = list_ec2_instances(
        role_arn=payload.role_arn,
        external_id=payload.external_id,
        region=payload.region,
    )

    account = create_account(
        db,
        account_name=payload.account_name,
        role_arn=payload.role_arn,
        external_id=payload.external_id,
    )

    return account.id, account.account_name, account.role_arn, instances, account.created_at
