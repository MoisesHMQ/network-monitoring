from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.cost_service import (
    build_costs_dashboard,
    collect_daily_costs_for_all_accounts,
    list_costs,
)

router = APIRouter(prefix="/costs", tags=["costs"])


@router.post("/collect")
def collect_costs_now(
    lookback_days: int = Query(default=2, ge=1, le=30),
    db: Session = Depends(get_db),
) -> dict:
    counts = collect_daily_costs_for_all_accounts(db, days=lookback_days)
    return {
        "lookback_days": lookback_days,
        "collected_by_account": counts,
        "total_cost_rows": sum(counts.values()),
    }


@router.get("")
def get_costs(
    account_id: int | None = Query(default=None),
    service: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=1000, ge=1, le=10000),
    db: Session = Depends(get_db),
) -> dict:
    costs = list_costs(
        db,
        account_id=account_id,
        service=service,
        days=days,
        limit=limit,
    )
    return {
        "items": [
            {
                "id": cost.id,
                "account_id": cost.account_id,
                "service": cost.service,
                "amount": cost.amount,
                "date": cost.date.isoformat(),
            }
            for cost in costs
        ]
    }


@router.get("/dashboard")
def get_costs_dashboard(
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=3000, ge=100, le=20000),
    db: Session = Depends(get_db),
) -> dict:
    return build_costs_dashboard(db, days=days, limit=limit)


@router.get("/dashboard/view", response_class=HTMLResponse)
def view_costs_dashboard(
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=3000, ge=100, le=20000),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    dashboard = build_costs_dashboard(db, days=days, limit=limit)
    top_services_rows = "".join(
        [
            (
                "<tr>"
                f"<td>{item['service']}</td>"
                f"<td>{item['amount']:.2f}</td>"
                "</tr>"
            )
            for item in dashboard["top_services"]
        ]
    )
    if not top_services_rows:
        top_services_rows = "<tr><td colspan='2'>No cost data available.</td></tr>"

    daily_rows = "".join(
        [
            (
                "<tr>"
                f"<td>{item['date']}</td>"
                f"<td>{item['amount']:.2f}</td>"
                "</tr>"
            )
            for item in dashboard["daily_totals"][:20]
        ]
    )
    if not daily_rows:
        daily_rows = "<tr><td colspan='2'>No daily totals available.</td></tr>"

    html = f"""
    <!DOCTYPE html>
    <html lang="en">
      <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>Cost Dashboard</title>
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
            max-width: 1100px;
          }}
          .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
            gap: 12px;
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
          }}
          th {{
            background: #e2e8f0;
          }}
        </style>
      </head>
      <body>
        <div class="panel">
          <h1>Cost Dashboard (USD)</h1>
          <div class="grid">
            <div>
              <h3>Top Services</h3>
              <table>
                <thead><tr><th>Service</th><th>Amount</th></tr></thead>
                <tbody>{top_services_rows}</tbody>
              </table>
            </div>
            <div>
              <h3>Daily Totals</h3>
              <table>
                <thead><tr><th>Date</th><th>Amount</th></tr></thead>
                <tbody>{daily_rows}</tbody>
              </table>
            </div>
          </div>
        </div>
      </body>
    </html>
    """
    return HTMLResponse(content=html)
