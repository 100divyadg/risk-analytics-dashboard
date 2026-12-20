import numpy as np
import pandas as pd
import pytest

from app import create_app
from app.data import build_portfolios_from_prices, load_prices_csv


def _prices(n_days=420, tickers=("AAA", "BBB", "CCC", "DDD", "EEE", "FFF")):
    rng = np.random.default_rng(7)
    dates = pd.bdate_range("2023-01-02", periods=n_days)
    steps = rng.normal(0.0004, rng.uniform(0.008, 0.02, len(tickers)), (n_days, len(tickers)))
    return pd.DataFrame(100 * np.cumprod(1 + steps, axis=0), index=dates, columns=list(tickers))


@pytest.fixture
def wide_csv(tmp_path):
    path = tmp_path / "wide.csv"
    _prices().to_csv(path, index_label="Date")
    return str(path)


@pytest.fixture
def long_csv(tmp_path):
    """Layout of many Kaggle stock datasets: date, open, high, low, close, volume, Name."""
    frames = []
    for name, series in _prices().items():
        frames.append(
            pd.DataFrame(
                {"date": series.index.strftime("%Y-%m-%d"), "open": series.values,
                 "high": series.values, "low": series.values, "close": series.values,
                 "volume": 1000, "Name": name}
            )
        )
    path = tmp_path / "long.csv"
    pd.concat(frames).to_csv(path, index=False)
    return str(path)


def test_loads_wide_format(wide_csv):
    prices = load_prices_csv(wide_csv)
    assert prices.shape == (420, 6)
    assert list(prices.columns) == ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]


def test_loads_long_kaggle_format(long_csv):
    prices = load_prices_csv(long_csv)
    assert prices.shape == (420, 6)
    assert list(prices.columns) == sorted(prices.columns)


def test_limits_number_of_assets(wide_csv):
    assert load_prices_csv(wide_csv, max_assets=3).shape[1] == 3


def test_asset_selection_is_deterministic_when_history_ties(tmp_path):
    tickers = ("ZZZ", "MMM", "AAA", "QQQ", "BBB", "YYY")
    path = tmp_path / "ties.csv"
    _prices(tickers=tickers).to_csv(path, index_label="Date")
    picked = list(load_prices_csv(str(path), max_assets=3).columns)
    assert picked == ["AAA", "BBB", "MMM"]


def test_rejects_short_history(tmp_path):
    path = tmp_path / "short.csv"
    _prices(n_days=100).to_csv(path, index_label="Date")
    with pytest.raises(ValueError):
        load_prices_csv(str(path))


def test_rejects_single_asset(tmp_path):
    path = tmp_path / "one.csv"
    _prices(tickers=("AAA",)).to_csv(path, index_label="Date")
    with pytest.raises(ValueError):
        load_prices_csv(str(path))


def test_portfolios_are_built_from_prices(wide_csv):
    portfolios = build_portfolios_from_prices(load_prices_csv(wide_csv))
    assert set(portfolios) == {"equal_weight", "gmv", "high_vol", "low_vol"}
    vols = {k: v[1].std() for k, v in portfolios.items()}
    assert vols["gmv"] <= vols["equal_weight"]
    assert vols["low_vol"] < vols["high_vol"]


def test_api_serves_real_data(long_csv):
    app = create_app({"DATABASE_URL": "sqlite:///:memory:", "PRICES_CSV": long_csv})
    client = app.test_client()
    names = {p["name"] for p in client.get("/api/portfolios").get_json()}
    assert names == {"equal_weight", "gmv", "high_vol", "low_vol"}
    risk = client.get("/api/portfolios/equal_weight/risk").get_json()
    assert all(m["es"] >= m["var"] > 0 for m in risk["methods"])
    assert client.get("/api/portfolios/gmv/backtest").status_code == 200


def test_reseed_replaces_simulated_data_with_real_data(tmp_path, wide_csv):
    url = f"sqlite:///{tmp_path / 'risk.db'}"
    first = create_app({"DATABASE_URL": url})
    assert {p["name"] for p in first.test_client().get("/api/portfolios").get_json()} == {"equity", "bond", "gmv"}
    second = create_app({"DATABASE_URL": url, "PRICES_CSV": wide_csv, "RESEED": True})
    names = {p["name"] for p in second.test_client().get("/api/portfolios").get_json()}
    assert names == {"equal_weight", "gmv", "high_vol", "low_vol"}
