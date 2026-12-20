"""Synthetic market data.

The project uses simulated daily returns so it runs anywhere with no data licence.
Returns are drawn from a multivariate Student t distribution (fat tails) with a
stress period of higher volatility, which makes the tail risk methods meaningful.
You can replace this module with real price data and keep the rest unchanged.
"""

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ASSETS = ["EQ_A", "EQ_B", "EQ_C", "BD_A", "BD_B", "BD_C"]
ANNUAL_VOL = np.array([0.22, 0.26, 0.19, 0.06, 0.08, 0.05])
ANNUAL_DRIFT = np.array([0.08, 0.09, 0.07, 0.03, 0.035, 0.025])
CORR = np.array(
    [
        [1.00, 0.70, 0.65, -0.10, -0.05, -0.10],
        [0.70, 1.00, 0.60, -0.05, -0.05, -0.08],
        [0.65, 0.60, 1.00, -0.10, -0.05, -0.05],
        [-0.10, -0.05, -0.10, 1.00, 0.60, 0.55],
        [-0.05, -0.05, -0.05, 0.60, 1.00, 0.50],
        [-0.10, -0.08, -0.05, 0.55, 0.50, 1.00],
    ]
)
TRADING_DAYS = 252


def simulate_asset_returns(n_days: int = 1008, seed: int = 42, df: int = 5) -> pd.DataFrame:
    """Simulate daily returns for six assets (three equity, three bond)."""
    rng = np.random.default_rng(seed)
    daily_vol = ANNUAL_VOL / np.sqrt(TRADING_DAYS)
    cov = np.outer(daily_vol, daily_vol) * CORR
    chol = np.linalg.cholesky(cov)
    normals = rng.standard_normal((n_days, len(ASSETS))) @ chol.T
    # Scale to a Student t with unit variance so volatility stays as specified.
    chi = rng.chisquare(df, size=(n_days, 1)) / df
    t_shocks = normals / np.sqrt(chi) * np.sqrt((df - 2) / df)
    returns = t_shocks + ANNUAL_DRIFT / TRADING_DAYS
    # A stress window with higher volatility to create volatility clustering.
    start, end = int(n_days * 0.55), int(n_days * 0.62)
    returns[start:end] *= 1.9
    dates = pd.bdate_range(end="2026-10-30", periods=n_days)
    return pd.DataFrame(returns, index=dates, columns=ASSETS)


def gmv_weights(cov: np.ndarray) -> np.ndarray:
    """Long only global minimum variance weights."""
    n = cov.shape[0]
    scaled = cov * 1e4  # daily covariances are tiny, so rescale for the optimiser
    result = minimize(
        lambda w: w @ scaled @ w,
        np.full(n, 1.0 / n),
        method="SLSQP",
        bounds=[(0.0, 1.0)] * n,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1.0}],
    )
    weights = np.clip(result.x, 0.0, None)
    return weights / weights.sum()


def build_portfolios(asset_returns: pd.DataFrame) -> dict:
    """Return a dict of portfolio name to (description, daily return Series)."""
    eq = ["EQ_A", "EQ_B", "EQ_C"]
    bd = ["BD_A", "BD_B", "BD_C"]
    equity = asset_returns[eq].mean(axis=1)
    bond = asset_returns[bd].mean(axis=1)
    weights = gmv_weights(asset_returns.cov().to_numpy())
    gmv = asset_returns.to_numpy() @ weights
    return {
        "equity": ("Equal weight equity portfolio (three equity assets)", equity),
        "bond": ("Equal weight bond portfolio (three bond assets)", bond),
        "gmv": (
            "Long only global minimum variance portfolio across all six assets",
            pd.Series(gmv, index=asset_returns.index),
        ),
    }


# ---------------------------------------------------------------------------
# Real market data from a CSV file (for example a Kaggle dataset)
# ---------------------------------------------------------------------------

_DATE_NAMES = ("date", "datetime", "timestamp", "day")
_TICKER_NAMES = ("name", "ticker", "symbol", "stock", "asset")
_PRICE_NAMES = ("adj close", "adj_close", "adjclose", "close", "price")


def load_prices_csv(path: str, max_assets: int = 30) -> pd.DataFrame:
    """Read a prices CSV and return a table of prices (dates by assets).

    Two layouts are supported:
      Wide: a date column and one price column per asset.
      Long: columns for date, ticker (name, ticker or symbol) and close price,
            which is the layout of most Kaggle stock datasets.
    At most `max_assets` assets with the most complete history are kept, so the
    optimiser stays fast. Ties are broken alphabetically by ticker.
    """
    raw = pd.read_csv(path)
    raw.columns = [str(c).strip() for c in raw.columns]
    # Match column roles case insensitively, but keep the original names so tickers
    # in a wide CSV (for example AAPL) are not lowercased.
    lower = {c.lower(): c for c in raw.columns}
    date_col = next((lower[n] for n in lower if n in _DATE_NAMES), raw.columns[0])
    raw[date_col] = pd.to_datetime(raw[date_col], errors="coerce")
    raw = raw.dropna(subset=[date_col])

    ticker_col = next((lower[n] for n in lower if n in _TICKER_NAMES), None)
    price_col = next((lower[n] for n in _PRICE_NAMES if n in lower), None)
    if ticker_col and price_col:
        prices = raw.pivot_table(index=date_col, columns=ticker_col, values=price_col)
    else:
        prices = raw.set_index(date_col).select_dtypes(include="number")
        prices = prices.drop(columns=[c for c in prices.columns if c.lower() == "volume"])

    prices = prices.sort_index()
    prices = prices[~prices.index.duplicated(keep="last")]
    prices = prices.dropna(axis=1, thresh=int(len(prices) * 0.95))
    if prices.shape[1] < 2:
        raise ValueError("The CSV needs at least two assets with price history")
    # Most complete history first; ties (common when most stocks have full history)
    # are broken alphabetically so the same CSV always gives the same selection.
    completeness = prices.notna().sum()
    ranked = sorted(completeness.index, key=lambda c: (-completeness[c], str(c)))
    keep = sorted(ranked[:max_assets], key=str)
    prices = prices[keep].ffill(limit=3).dropna()
    if len(prices) < 300:
        raise ValueError("At least 300 dates of overlapping prices are needed")
    return prices


def build_portfolios_from_prices(prices: pd.DataFrame) -> dict:
    """Build portfolios from real prices: equal weight, minimum variance and volatility groups."""
    returns = prices.pct_change().dropna()
    n = returns.shape[1]
    vol = returns.std().sort_values()
    third = max(1, n // 3)
    low, high = list(vol.index[:third]), list(vol.index[-third:])
    weights = gmv_weights(returns.cov().to_numpy())
    return {
        "equal_weight": (f"Equal weight portfolio of {n} assets", returns.mean(axis=1)),
        "gmv": (
            f"Long only global minimum variance portfolio of {n} assets",
            pd.Series(returns.to_numpy() @ weights, index=returns.index),
        ),
        "high_vol": (f"Equal weight of the {third} most volatile assets", returns[high].mean(axis=1)),
        "low_vol": (f"Equal weight of the {third} least volatile assets", returns[low].mean(axis=1)),
    }
