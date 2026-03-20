from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.account import AccountConnectRequest, AccountConnectResponse
from app.services.aws_service import AwsConnectionError, connect_account

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.post("/connect", response_model=AccountConnectResponse, status_code=status.HTTP_201_CREATED)
def connect_account_endpoint(
    payload: AccountConnectRequest,
    db: Session = Depends(get_db),
) -> AccountConnectResponse:
    try:
        account_id, account_name, role_arn, instances, created_at = connect_account(db, payload)
    except AwsConnectionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return AccountConnectResponse(
        account_id=account_id,
        account_name=account_name,
        role_arn=role_arn,
        region=payload.region,
        created_at=created_at,
        instances=instances,
    )
