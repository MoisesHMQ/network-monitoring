from datetime import datetime

from pydantic import BaseModel, Field


class AccountConnectRequest(BaseModel):
    account_name: str = Field(min_length=1, max_length=120)
    role_arn: str = Field(min_length=20, max_length=255)
    external_id: str | None = Field(default=None, max_length=255)
    region: str = Field(default="us-east-1", min_length=1, max_length=30)


class InstanceSummary(BaseModel):
    instance_id: str
    instance_type: str
    state: str
    availability_zone: str | None = None


class AccountConnectResponse(BaseModel):
    account_id: int
    account_name: str
    role_arn: str
    region: str
    created_at: datetime
    instances: list[InstanceSummary]
