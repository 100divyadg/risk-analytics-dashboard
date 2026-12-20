def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_lists_three_seeded_portfolios(client):
    data = client.get("/api/portfolios").get_json()
    assert {p["name"] for p in data} == {"equity", "bond", "gmv"}
    assert all(p["observations"] == 1008 for p in data)


def test_returns_endpoint(client):
    data = client.get("/api/portfolios/equity/returns").get_json()
    assert len(data["dates"]) == len(data["returns"]) == len(data["cumulative"])


def test_risk_endpoint_returns_all_methods(client):
    data = client.get("/api/portfolios/equity/risk?confidence=0.99").get_json()
    methods = {m["method"] for m in data["methods"]}
    assert {"Historical", "Normal", "EWMA", "Cornish Fisher"} <= methods
    assert all(m["es"] >= m["var"] > 0 for m in data["methods"])


def _method(data, label):
    return next(m for m in data["methods"] if m["method"] == label)


def test_equity_is_riskier_than_bond(client):
    equity = _method(client.get("/api/portfolios/equity/risk").get_json(), "Historical")["var"]
    bond = _method(client.get("/api/portfolios/bond/risk").get_json(), "Historical")["var"]
    assert equity > bond


def test_gmv_is_least_volatile(client):
    vols = {
        name: client.get(f"/api/portfolios/{name}/risk").get_json()["stats"]["volatility_daily"]
        for name in ("equity", "bond", "gmv")
    }
    assert vols["gmv"] <= min(vols["equity"], vols["bond"]) * 1.05


def test_backtest_endpoint(client):
    data = client.get("/api/portfolios/equity/backtest?confidence=0.99&window=250").get_json()
    assert data["observations_tested"] == len(data["dates"]) == len(data["var_series"])
    assert "p_value" in data["kupiec"]


def test_unknown_portfolio_returns_404(client):
    assert client.get("/api/portfolios/nope/risk").status_code == 404


def test_bad_confidence_returns_400(client):
    response = client.get("/api/portfolios/equity/risk?confidence=2")
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_non_numeric_confidence_returns_400(client):
    assert client.get("/api/portfolios/equity/risk?confidence=abc").status_code == 400


def test_portfolio_list_has_date_range(client):
    data = client.get("/api/portfolios").get_json()
    for p in data:
        assert p["start"] < p["end"]
        assert p["description"]


def test_skipped_methods_are_reported_with_a_reason(client):
    data = client.get("/api/portfolios/bond/risk?confidence=0.99").get_json()
    returned = {m["method"] for m in data["methods"]}
    skipped = {s["method"]: s["reason"] for s in data["skipped"]}
    # The simulated bond portfolio has excess kurtosis above 10, where Cornish Fisher breaks.
    assert "Cornish Fisher" in skipped and "Cornish Fisher" not in returned
    assert "kurtosis" in skipped["Cornish Fisher"]
    assert returned | set(skipped) == {"Historical", "Normal", "EWMA", "Cornish Fisher", "EVT"}


def test_evt_is_skipped_at_threshold_confidence(client):
    data = client.get("/api/portfolios/equity/risk?confidence=0.9").get_json()
    assert "EVT" in {s["method"] for s in data["skipped"]}
