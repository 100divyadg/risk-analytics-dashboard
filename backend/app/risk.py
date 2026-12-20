"""Value at Risk (VaR) and Expected Shortfall (ES) methods.

All functions take a 1D array of simple daily returns and a confidence level such
as 0.99. They return VaR and ES as positive loss figures (a loss of 2 percent is
0.02). Methods: historical simulation, normal (parametric), EWMA, Cornish Fisher
and extreme value theory (peaks over threshold with a generalised Pareto fit).
"""

from dataclasses import dataclass

import numpy as np
from scipy import integrate, stats


@dataclass
class RiskResult:
    method: str
    var: float
    es: float

    def as_dict(self) -> dict:
        return {"method": self.method, "var": float(self.var), "es": float(self.es)}


def _clean(returns) -> np.ndarray:
    arr = np.asarray(returns, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size < 30:
        raise ValueError("At least 30 observations are required")
    return arr


def _check_confidence(confidence: float) -> None:
    if not 0.5 < confidence < 1.0:
        raise ValueError("confidence must be between 0.5 and 1")


def historical(returns, confidence: float = 0.99) -> RiskResult:
    """Historical simulation: empirical loss quantile and tail average."""
    _check_confidence(confidence)
    losses = -_clean(returns)
    var = np.quantile(losses, confidence)
    tail = losses[losses >= var]
    return RiskResult("Historical", var, tail.mean())


def normal(returns, confidence: float = 0.99) -> RiskResult:
    """Parametric VaR and ES assuming normally distributed returns."""
    _check_confidence(confidence)
    arr = _clean(returns)
    mu, sigma = arr.mean(), arr.std(ddof=1)
    z = stats.norm.ppf(confidence)
    var = -mu + sigma * z
    es = -mu + sigma * stats.norm.pdf(z) / (1 - confidence)
    return RiskResult("Normal", var, es)


def ewma(returns, confidence: float = 0.99, decay: float = 0.94) -> RiskResult:
    """RiskMetrics style EWMA volatility with a zero mean normal assumption."""
    _check_confidence(confidence)
    if not 0.5 < decay < 1.0:
        raise ValueError("decay must be between 0.5 and 1")
    arr = _clean(returns)
    variance = arr[:30].var(ddof=1)
    for r in arr[30:]:
        variance = decay * variance + (1 - decay) * r**2
    sigma = np.sqrt(variance)
    z = stats.norm.ppf(confidence)
    var = sigma * z
    es = sigma * stats.norm.pdf(z) / (1 - confidence)
    return RiskResult("EWMA", var, es)


def _cf_z(z, skew: float, ex_kurt: float):
    """Cornish Fisher adjusted standard quantile for a standard normal quantile z."""
    return (
        z
        + (z**2 - 1) * skew / 6
        + (z**3 - 3 * z) * ex_kurt / 24
        - (2 * z**3 - 5 * z) * skew**2 / 36
    )


def _cf_quantile(p: float, mu: float, sigma: float, skew: float, ex_kurt: float) -> float:
    return mu + sigma * _cf_z(stats.norm.ppf(p), skew, ex_kurt)


def _cf_is_monotone(skew: float, ex_kurt: float) -> bool:
    """True if the adjusted quantile rises steadily over the loss tail and up to the median.

    For high kurtosis or skew the expansion folds back on itself, and its VaR and ES
    are then meaningless. The check runs from the 1 in a million quantile to the median.
    """
    z = np.linspace(stats.norm.ppf(1e-6), 0.0, 2000)
    return bool(np.all(np.diff(_cf_z(z, skew, ex_kurt)) > 0))


def cornish_fisher(returns, confidence: float = 0.99) -> RiskResult:
    """Cornish Fisher expansion that adjusts the normal quantile for skew and kurtosis.

    ES is the exact average of the adjusted quantile over the tail, computed by
    integrating over the standard normal density. The method is skipped when the
    expansion is not monotone for the sample's skew and kurtosis.
    """
    _check_confidence(confidence)
    arr = _clean(returns)
    mu, sigma = arr.mean(), arr.std(ddof=1)
    skew, ex_kurt = stats.skew(arr), stats.kurtosis(arr)
    if not _cf_is_monotone(skew, ex_kurt):
        raise ValueError(
            f"Cornish Fisher is not valid for this skew ({skew:.2f}) and "
            f"excess kurtosis ({ex_kurt:.2f})"
        )
    alpha = 1 - confidence
    z_alpha = stats.norm.ppf(alpha)
    var = -(mu + sigma * _cf_z(z_alpha, skew, ex_kurt))
    # ES = -(1/alpha) * integral of the quantile over p in (0, alpha); with p = Phi(z)
    # this becomes an integral over z of the adjusted quantile times the normal density.
    tail_mean_z, _ = integrate.quad(
        lambda z: _cf_z(z, skew, ex_kurt) * stats.norm.pdf(z), -np.inf, z_alpha
    )
    es = -(mu + sigma * tail_mean_z / alpha)
    return RiskResult("Cornish Fisher", var, es)


def evt(returns, confidence: float = 0.99, threshold_quantile: float = 0.90) -> RiskResult:
    """Extreme value theory: peaks over threshold with a generalised Pareto fit."""
    _check_confidence(confidence)
    if confidence <= threshold_quantile:
        raise ValueError(
            f"EVT needs a confidence above the threshold quantile ({threshold_quantile})"
        )
    losses = -_clean(returns)
    u = np.quantile(losses, threshold_quantile)
    exceedances = losses[losses > u] - u
    if exceedances.size < 20:
        raise ValueError("Too few threshold exceedances for an EVT fit")
    xi, _, beta = stats.genpareto.fit(exceedances, floc=0)
    if xi >= 1:
        raise ValueError("Fitted tail index is too heavy for a finite ES")
    n, n_u = losses.size, exceedances.size
    ratio = (n / n_u) * (1 - confidence)
    if abs(xi) < 1e-8:
        var = u - beta * np.log(ratio)
    else:
        var = u + (beta / xi) * (ratio ** (-xi) - 1)
    es = var / (1 - xi) + (beta - xi * u) / (1 - xi)
    return RiskResult("EVT", var, es)


METHODS = {
    "historical": historical,
    "normal": normal,
    "ewma": ewma,
    "cornish_fisher": cornish_fisher,
    "evt": evt,
}


METHOD_LABELS = {
    "historical": "Historical",
    "normal": "Normal",
    "ewma": "EWMA",
    "cornish_fisher": "Cornish Fisher",
    "evt": "EVT",
}


def run_methods(returns, confidence: float = 0.99) -> tuple[list, list]:
    """Run every method. Returns (results, skipped), where skipped lists each
    method that could not be fitted together with the reason."""
    results, skipped = [], []
    for key, func in METHODS.items():
        try:
            results.append(func(returns, confidence))
        except ValueError as error:
            skipped.append({"method": METHOD_LABELS[key], "reason": str(error)})
    return results, skipped


def all_methods(returns, confidence: float = 0.99) -> list:
    """Run every method. A method that cannot be fitted is skipped."""
    return run_methods(returns, confidence)[0]


def summary_stats(returns) -> dict:
    arr = _clean(returns)
    return {
        "observations": int(arr.size),
        "mean_daily": float(arr.mean()),
        "volatility_daily": float(arr.std(ddof=1)),
        "volatility_annual": float(arr.std(ddof=1) * np.sqrt(252)),
        "skewness": float(stats.skew(arr)),
        "excess_kurtosis": float(stats.kurtosis(arr)),
        "worst_day": float(arr.min()),
        "best_day": float(arr.max()),
    }


def kupiec_pof(exceptions: int, observations: int, confidence: float) -> dict:
    """Kupiec proportion of failures test for a VaR model."""
    p = 1 - confidence
    x, t = exceptions, observations
    if t == 0:
        raise ValueError("No observations to test")
    if x == 0:
        lr = -2 * t * np.log(1 - p)
    elif x == t:
        lr = -2 * t * np.log(p)
    else:
        lr = -2 * (
            (t - x) * np.log(1 - p)
            + x * np.log(p)
            - (t - x) * np.log(1 - x / t)
            - x * np.log(x / t)
        )
    p_value = float(1 - stats.chi2.cdf(lr, df=1))
    return {"lr_statistic": float(lr), "p_value": p_value, "reject_model": p_value < 0.05}


def rolling_backtest(returns, confidence: float = 0.99, window: int = 250) -> dict:
    """Backtest historical VaR using a rolling window.

    Each day's VaR is estimated from the previous `window` returns and compared
    with that day's actual return. An exception is a day when the loss exceeded VaR.
    """
    _check_confidence(confidence)
    arr = np.asarray(returns, dtype=float)
    if np.isnan(arr).any():
        raise ValueError("returns contain missing values")
    if window < 30 or arr.size <= window:
        raise ValueError("window must be at least 30 and smaller than the sample size")
    var_series, exception_flags = [], []
    for i in range(window, arr.size):
        past = -arr[i - window : i]
        var = float(np.quantile(past, confidence))
        var_series.append(var)
        exception_flags.append(bool(-arr[i] > var))
    exceptions = int(sum(exception_flags))
    tested = len(var_series)
    return {
        "window": window,
        "observations_tested": tested,
        "exceptions": exceptions,
        "expected_exceptions": float(tested * (1 - confidence)),
        "exception_rate": exceptions / tested,
        "kupiec": kupiec_pof(exceptions, tested, confidence),
        "var_series": var_series,
        "exception_flags": exception_flags,
    }
