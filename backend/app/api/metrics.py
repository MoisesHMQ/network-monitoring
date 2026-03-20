from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.metrics_service import (
    DEFAULT_AWS_REGION,
    build_dashboard_data,
    collect_metrics_for_all_accounts,
    list_metrics,
)

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.post("/collect")
def collect_metrics_now(
    window_minutes: int = Query(default=10, ge=5, le=10),
    region: str = Query(default=DEFAULT_AWS_REGION),
    db: Session = Depends(get_db),
) -> dict:
    counts = collect_metrics_for_all_accounts(
        db,
        window_minutes=window_minutes,
        region=region,
    )
    return {
        "window_minutes": window_minutes,
        "region": region,
        "collected_by_account": counts,
        "total_metrics": sum(counts.values()),
    }


@router.get("")
def get_metrics(
    account_id: int | None = Query(default=None),
    service: str | None = Query(default=None),
    metric_name: str | None = Query(default=None),
    minutes: int = Query(default=60, ge=1, le=1440),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    metrics = list_metrics(
        db,
        account_id=account_id,
        service=service,
        metric_name=metric_name,
        minutes=minutes,
        limit=limit,
    )

    return {
        "items": [
            {
                "id": metric.id,
                "account_id": metric.account_id,
                "service": metric.service,
                "metric_name": metric.metric_name,
                "value": metric.value,
                "timestamp": metric.timestamp.isoformat(),
            }
            for metric in metrics
        ]
    }


@router.get("/dashboard")
def get_dashboard_data(
    minutes: int = Query(default=180, ge=1, le=10080),
    limit: int = Query(default=500, ge=1, le=5000),
    db: Session = Depends(get_db),
) -> dict:
    return build_dashboard_data(db, minutes=minutes, limit=limit)


@router.get("/dashboard/view", response_class=HTMLResponse)
def view_dashboard(
    minutes: int = Query(default=180, ge=1, le=10080),
    limit: int = Query(default=500, ge=1, le=5000),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    dashboard = build_dashboard_data(db, minutes=minutes, limit=limit)
    latest_rows = "".join(
        [
            (
                "<tr>"
                f"<td>{item['account_id']}</td>"
                f"<td>{item['service']}</td>"
                f"<td>{item['metric_name']}</td>"
                f"<td>{item['value']:.4f}</td>"
                f"<td>{item['timestamp']}</td>"
                "</tr>"
            )
            for item in dashboard["latest_metrics"]
        ]
    )
    if not latest_rows:
        latest_rows = (
            "<tr>"
            "<td colspan='5'>No metrics available yet. "
            "Wait for the batch job or call POST /metrics/collect.</td>"
            "</tr>"
        )

    html = f"""
    <!DOCTYPE html>
    <html lang="en">
      <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>Metrics Dashboard</title>
        <style>
          body {{
            margin: 24px;
            font-family: Consolas, "Courier New", monospace;
            background: #f4f6f8;
            color: #1f2937;
          }}
          .card {{
            background: #ffffff;
            border: 1px solid #d1d5db;
            border-radius: 8px;
            padding: 16px;
            max-width: 1200px;
          }}
          h1 {{
            margin-top: 0;
            margin-bottom: 8px;
          }}
          .meta {{
            font-size: 13px;
            color: #4b5563;
            margin-bottom: 16px;
          }}
          table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 14px;
          }}
          th, td {{
            border: 1px solid #e5e7eb;
            padding: 8px;
            text-align: left;
          }}
          th {{
            background: #eef2ff;
          }}
        </style>
      </head>
      <body>
        <div class="card">
          <h1>Metrics Dashboard</h1>
          <div class="meta">Generated at: {dashboard["generated_at"]}</div>
          <table>
            <thead>
              <tr>
                <th>Account</th>
                <th>Service</th>
                <th>Metric</th>
                <th>Value</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>{latest_rows}</tbody>
          </table>
        </div>
      </body>
    </html>
    """
    return HTMLResponse(content=html)
