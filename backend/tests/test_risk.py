import numpy as np
import pytest
from scipy import integrate, stats

from app import risk


@pytest.fixture
def normal_returns():
    rng = np.random.default_rng(0)
    return rng.normal(0.0003, 0.01, 5000)


@pytest.fixture
def fat_tailed_returns():
    rng = np.random.default_rng(1)
    return stats.t.rvs(df=4, size=5000, random_state=rng) * 0.006


def test_historical_var_matches_quantile(normal_returns):
    result = risk.historical(normal_returns, 0.99)
    assert result.var == pytest.approx(np.quantile(-normal_returns, 0.99))


def test_es_is_at_least_var_for_every_method(fat_tailed_returns):
    for result in risk.all_methods(fat_tailed_returns, 0.99):
        assert result.es >= result.var > 0, result.method


def test_normal_var_close_to_theory(normal_returns):
    result = risk.normal(normal_returns, 0.99)
    expected = -0.0003 + 0.01 * stats.norm.ppf(0.99)
    assert result.var == pytest.approx(expected, rel=0.1)


def test_higher_confidence_gives_higher_var(fat_tailed_returns):
    low = risk.historical(fat_tailed_returns, 0.95).var
    high = risk.historical(fat_tailed_returns, 0.99).var
    assert high > low


def test_evt_captures_fat_tails_better_than_normal(fat_tailed_returns):
    true_var = stats.t.ppf(0.995, df=4) * 0.006
    evt_error = abs(risk.evt(fat_tailed_returns, 0.995).var - true_var)
    normal_error = abs(risk.normal(fat_tailed_returns, 0.995).var - true_var)
    assert evt_error < normal_error


def test_ewma_reacts_to_recent_volatility():
    calm = np.random.default_rng(2).normal(0, 0.005, 500)
    shock = np.concatenate([calm, np.random.default_rng(3).normal(0, 0.03, 20)])
    assert risk.ewma(shock).var > risk.ewma(calm).var


def test_cornish_fisher_reduces_to_normal_for_normal_data(normal_returns):
    cf = risk.cornish_fisher(normal_returns, 0.99).var
    nm = risk.normal(normal_returns, 0.99).var
    assert cf == pytest.approx(nm, rel=0.1)


def test_too_few_observations_raises():
    with pytest.raises(ValueError):
        risk.historical(np.zeros(10))


def test_invalid_confidence_raises(normal_returns):
    with pytest.raises(ValueError):
        risk.historical(normal_returns, 1.5)


def test_kupiec_accepts_expected_exception_rate():
    result = risk.kupiec_pof(exceptions=5, observations=500, confidence=0.99)
    assert not result["reject_model"]


def test_kupiec_rejects_too_many_exceptions():
    result = risk.kupiec_pof(exceptions=30, observations=500, confidence=0.99)
    assert result["reject_model"]


def test_rolling_backtest_shapes(normal_returns):
    result = risk.rolling_backtest(normal_returns, 0.99, window=250)
    assert result["observations_tested"] == len(normal_returns) - 250
    assert len(result["var_series"]) == result["observations_tested"]
    assert result["exceptions"] == sum(result["exception_flags"])
    assert 0 <= result["kupiec"]["p_value"] <= 1


def test_rolling_backtest_window_too_large():
    with pytest.raises(ValueError):
        risk.rolling_backtest(np.zeros(100), 0.99, window=200)


def test_cornish_fisher_es_matches_exact_tail_integral():
    rng = np.random.default_rng(5)
    returns = stats.t.rvs(df=8, size=5000, random_state=rng) * 0.01
    mu, sigma = returns.mean(), returns.std(ddof=1)
    skew, kurt = stats.skew(returns), stats.kurtosis(returns)
    exact = -integrate.quad(
        lambda p: risk._cf_quantile(p, mu, sigma, skew, kurt), 0, 0.01, limit=200
    )[0] / 0.01
    result = risk.cornish_fisher(returns, 0.99)
    assert result.es == pytest.approx(exact, rel=1e-4)
    assert result.es > result.var


def test_cornish_fisher_rejects_non_monotone_expansion():
    rng = np.random.default_rng(1)
    returns = stats.t.rvs(df=3, size=5000, random_state=rng) * 0.01
    with pytest.raises(ValueError, match="Cornish Fisher"):
        risk.cornish_fisher(returns, 0.99)


def test_run_methods_reports_skipped_methods():
    rng = np.random.default_rng(1)
    returns = stats.t.rvs(df=3, size=5000, random_state=rng) * 0.01
    results, skipped = risk.run_methods(returns, 0.99)
    assert "Cornish Fisher" in {s["method"] for s in skipped}
    assert len(results) + len(skipped) == len(risk.METHODS)


def test_evt_rejects_confidence_at_or_below_threshold(fat_tailed_returns):
    with pytest.raises(ValueError, match="threshold"):
        risk.evt(fat_tailed_returns, 0.90, threshold_quantile=0.90)


def test_rolling_backtest_rejects_missing_values(normal_returns):
    data = normal_returns.copy()
    data[400] = np.nan
    with pytest.raises(ValueError, match="missing"):
        risk.rolling_backtest(data, 0.99, window=250)
