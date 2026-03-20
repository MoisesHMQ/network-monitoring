from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.alert_service import (
    AlertIngestError,
    AlertSetupError,
    build_alerts_dashboard,
    ingest_alert_webhook,
    list_alerts,
    setup_realtime_alerts,
)

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.post("/webhook", status_code=status.HTTP_201_CREATED)
def alert_webhook(
    payload: dict[str, Any],
    db: Session = Depends(get_db),
) -> dict:
    try:
        alert = ingest_alert_webhook(db, payload)
    except AlertIngestError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return {
        "id": alert.id,
        "account_id": alert.account_id,
        "type": alert.type,
        "severity": alert.severity,
        "message": alert.message,
        "created_at": alert.created_at.isoformat(),
    }


@router.post("/setup")
def setup_alerts(
    account_id: int = Query(..., gt=0),
    lambda_arn: str = Query(..., min_length=20, max_length=300),
    region: str = Query(default="us-east-1", min_length=1, max_length=30),
    cpu_threshold: float = Query(default=80.0, gt=0, le=100),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return setup_realtime_alerts(
            db,
            account_id=account_id,
            lambda_arn=lambda_arn,
            region=region,
            cpu_threshold=cpu_threshold,
        )
    except AlertSetupError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("")
def get_alerts(
    account_id: int | None = Query(default=None),
    severity: str | None = Query(default=None),
    minutes: int = Query(default=1440, ge=1, le=10080),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    alerts = list_alerts(
        db,
        account_id=account_id,
        severity=severity,
        minutes=minutes,
        limit=limit,
    )

    return {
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
        ]
    }


@router.get("/dashboard")
def get_alerts_dashboard(
    minutes: int = Query(default=1440, ge=1, le=10080),
    limit: int = Query(default=300, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> dict:
    return build_alerts_dashboard(db, minutes=minutes, limit=limit)


@router.get("/dashboard/view", response_class=HTMLResponse)
def view_alerts_dashboard(
    minutes: int = Query(default=1440, ge=1, le=10080),
    limit: int = Query(default=300, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    dashboard = build_alerts_dashboard(db, minutes=minutes, limit=limit)
    rows = "".join(
        [
            (
                "<tr>"
                f"<td>{item['created_at']}</td>"
                f"<td>{item['account_id']}</td>"
                f"<td>{item['type']}</td>"
                f"<td>{item['severity']}</td>"
                f"<td>{item['message']}</td>"
                "</tr>"
            )
            for item in dashboard["items"]
        ]
    )
    if not rows:
        rows = "<tr><td colspan='5'>No alerts received yet.</td></tr>"

    html = f"""
    <!DOCTYPE html>
    <html lang="en">
      <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>Alerts Dashboard</title>
        <style>
          body {{
            margin: 24px;
            font-family: Consolas, "Courier New", monospace;
            background: #f8fafc;
            color: #0f172a;
          }}
          .panel {{
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            padding: 16px;
            max-width: 1300px;
          }}
          .stats {{
            margin-bottom: 12px;
            font-size: 14px;
          }}
          table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
          }}
          th, td {{
            border: 1px solid #e2e8f0;
            padding: 8px;
            text-align: left;
            vertical-align: top;
          }}
          th {{
            background: #e2e8f0;
          }}
        </style>
      </head>
      <body>
        <div class="panel">
          <h1>Alerts Dashboard</h1>
          <div class="stats">
            Critical: {dashboard["counts"].get("critical", 0)} |
            Warning: {dashboard["counts"].get("warning", 0)} |
            Info: {dashboard["counts"].get("info", 0)}
          </div>
          <table>
            <thead>
              <tr>
                <th>Created At</th>
                <th>Account</th>
                <th>Type</th>
                <th>Severity</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>{rows}</tbody>
          </table>
        </div>
      </body>
    </html>
    """
    return HTMLResponse(content=html)
