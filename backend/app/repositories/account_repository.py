from sqlalchemy.orm import Session

from app.models.account import Account


def create_account(
    db: Session,
    *,
    account_name: str,
    role_arn: str,
    external_id: str | None,
) -> Account:
    account = Account(
        account_name=account_name,
        role_arn=role_arn,
        external_id=external_id,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return account
