from fastapi.testclient import TestClient


def test_metrics_collect_with_mock(client: TestClient, monkeypatch) -> None:
    def fake_collect(_db, *, window_minutes: int, region: str) -> dict[int, int]:
        assert window_minutes == 10
        assert region == "us-east-1"
        return {1: 4, 2: 3}

    monkeypatch.setattr("app.api.metrics.collect_metrics_for_all_accounts", fake_collect)

    response = client.post("/metrics/collect", params={"window_minutes": 10, "region": "us-east-1"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["collected_by_account"] == {"1": 4, "2": 3}
    assert payload["total_metrics"] == 7


def test_costs_collect_with_mock(client: TestClient, monkeypatch) -> None:
    def fake_collect(_db, *, days: int) -> dict[int, int]:
        assert days == 2
        return {1: 5}

    monkeypatch.setattr("app.api.costs.collect_daily_costs_for_all_accounts", fake_collect)

    response = client.post("/costs/collect", params={"lookback_days": 2})
    assert response.status_code == 200
    payload = response.json()
    assert payload["collected_by_account"] == {"1": 5}
    assert payload["total_cost_rows"] == 5


def test_insights_generate_with_mock(client: TestClient, monkeypatch) -> None:
    def fake_generate(_db, *, lookback_minutes: int) -> dict[int, int]:
        assert lookback_minutes == 60
        return {1: 2, 2: 1}

    monkeypatch.setattr("app.api.insights.generate_insights_for_all_accounts", fake_generate)

    response = client.post("/insights/generate", params={"lookback_minutes": 60})
    assert response.status_code == 200
    payload = response.json()
    assert payload["generated_by_account"] == {"1": 2, "2": 1}
    assert payload["total_insights"] == 3


def test_logs_search_with_mock(client: TestClient, monkeypatch) -> None:
    def fake_search(
        _db,
        *,
        service: str,
        account_id: int | None,
        region: str,
        minutes: int,
        limit: int,
        query: str | None,
        log_group: str | None,
    ) -> dict:
        assert service == "lambda"
        assert account_id == 1
        assert region == "us-east-1"
        assert minutes == 30
        assert limit == 50
        assert query == "ERROR"
        assert log_group is None
        return {
            "generated_at": "2026-03-20T00:00:00+00:00",
            "account_id": 1,
            "service": service,
            "region": region,
            "minutes": minutes,
            "limit": limit,
            "query": query,
            "log_group": log_group,
            "count": 1,
            "items": [
                {
                    "log_group": "/aws/lambda/demo",
                    "log_stream": "2026/03/20/[$LATEST]abcd",
                    "timestamp": "2026-03-20T00:00:00+00:00",
                    "message": "mock log line",
                }
            ],
        }

    monkeypatch.setattr("app.api.logs.search_logs_on_demand", fake_search)

    response = client.get(
        "/logs",
        params={
            "service": "lambda",
            "account_id": 1,
            "minutes": 30,
            "limit": 50,
            "query": "ERROR",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 1
    assert payload["items"][0]["message"] == "mock log line"
