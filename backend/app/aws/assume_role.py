import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, PartialCredentialsError


class AssumeRoleError(Exception):
    """Raised when it is not possible to assume the target AWS role."""


def assume_role_session(
    *,
    role_arn: str,
    external_id: str | None,
    region: str,
) -> boto3.Session:
    try:
        sts_client = boto3.client("sts", region_name=region)

        params: dict[str, str] = {
            "RoleArn": role_arn,
            "RoleSessionName": "network-monitoring-connect",
        }
        if external_id:
            params["ExternalId"] = external_id

        response = sts_client.assume_role(**params)
    except (ClientError, BotoCoreError, NoCredentialsError, PartialCredentialsError) as exc:
        raise AssumeRoleError(str(exc)) from exc

    credentials = response["Credentials"]
    return boto3.Session(
        aws_access_key_id=credentials["AccessKeyId"],
        aws_secret_access_key=credentials["SecretAccessKey"],
        aws_session_token=credentials["SessionToken"],
        region_name=region,
    )
