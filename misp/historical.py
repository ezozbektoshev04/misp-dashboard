"""Historical analysis primitives for the View 4 historical-analysis page.

All implemented in pure numpy/pandas (no statsmodels dependency) so the prototype
stays light:
  - HP (Hodrick-Prescott) filter for trend/cycle decomposition
  - Linear-trend forecast with ±σ envelope
  - 3-scenario fan (optimistic / base / pessimistic)
  - Summary statistics (mean, std, OLS slope, lag-1 autocorrelation, CV)
  - Cycle phase classification from the HP cycle component
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def hp_filter(values, lamb: float = 14400.0) -> tuple[np.ndarray, np.ndarray]:
    """Hodrick-Prescott filter — pure numpy implementation.

    Solves min Σ(yₜ - τₜ)² + λ Σ((τₜ₊₁ - τₜ) - (τₜ - τₜ₋₁))² as a sparse linear
    system. Returns (trend, cycle) where values = trend + cycle.

    λ = 14400 is the Ravn-Uhlig (2002) recommendation for monthly data
    (1600 for quarterly).
    """
    y = np.asarray(values, dtype=float)
    n = len(y)
    if n < 4:
        return y.copy(), np.zeros(n)
    # Second-difference matrix: (n-2) × n
    K = np.zeros((n - 2, n))
    for i in range(n - 2):
        K[i, i:i + 3] = [1.0, -2.0, 1.0]
    A = np.eye(n) + lamb * (K.T @ K)
    trend = np.linalg.solve(A, y)
    cycle = y - trend
    return trend, cycle


def linear_forecast(values, periods: int = 6, sigma_band: float = 1.5) -> dict:
    """Linear-trend extrapolation with a ±σ envelope band.

    Returns dict with: forecast (mean), lower, upper, slope, intercept,
    residual_std. Lengths of forecast/lower/upper = `periods`.
    """
    y = np.asarray(values, dtype=float)
    n = len(y)
    if n < 2:
        z = np.zeros(periods)
        return {"forecast": z, "lower": z, "upper": z,
                "slope": 0.0, "intercept": 0.0, "residual_std": 0.0}
    x = np.arange(n, dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    fitted = slope * x + intercept
    residual_std = float(np.std(y - fitted))
    fx = np.arange(n, n + periods, dtype=float)
    fy = slope * fx + intercept
    return {
        "forecast": fy,
        "lower": fy - sigma_band * residual_std,
        "upper": fy + sigma_band * residual_std,
        "slope": float(slope),
        "intercept": float(intercept),
        "residual_std": residual_std,
    }


def scenarios(values, periods: int = 6) -> dict:
    """Three-scenario fan — optimistic / base / pessimistic.

    Optimistic = base + 1σ; pessimistic = base − 1σ; base = linear extrapolation.
    Probabilities are heuristic (matches the View 4 mockup: 25 / 55 / 20).
    """
    f = linear_forecast(values, periods=periods, sigma_band=1.0)
    return {
        "optimistic": f["forecast"] + f["residual_std"],
        "base": f["forecast"],
        "pessimistic": f["forecast"] - f["residual_std"],
        "probabilities": {"optimistic": 0.25, "base": 0.55, "pessimistic": 0.20},
        "residual_std": f["residual_std"],
        "horizon": periods,
    }


def summary_stats(values) -> dict:
    """Mean, std, OLS slope (per period), lag-1 autocorrelation, coefficient of variation."""
    y = np.asarray(values, dtype=float)
    n = len(y)
    if n == 0:
        return {"mean": 0.0, "std": 0.0, "n": 0, "ols_slope": 0.0,
                "autocorr_lag1": float("nan"), "cv": float("nan")}
    mean = float(np.mean(y))
    std = float(np.std(y))
    if n >= 2:
        x = np.arange(n, dtype=float)
        slope, _ = np.polyfit(x, y, 1)
    else:
        slope = 0.0
    s = pd.Series(y)
    lag1 = float(s.autocorr(lag=1)) if n > 1 else float("nan")
    cv = (std / mean) if mean != 0 else float("nan")
    return {
        "mean": mean,
        "std": std,
        "n": n,
        "ols_slope": float(slope),
        "autocorr_lag1": lag1,
        "cv": cv,
    }


def cycle_phase(cycle) -> dict:
    """Classify the current phase from the HP filter cycle component."""
    c = np.asarray(cycle, dtype=float)
    if len(c) < 3:
        return {"phase": "Маълумот етарли эмас", "amplitude": 0.0,
                "length_months": 0, "current_deviation": 0.0}
    last = float(c[-1])
    amplitude = float(np.std(c))
    threshold = 0.5 * amplitude
    if last > threshold:
        phase = "Кенгайиш"  # expansion
    elif last < -threshold:
        phase = "Қисқариш"  # contraction
    else:
        phase = "Барқарор"  # stable
    sign = np.sign(c)
    zero_crossings = np.where(np.diff(sign) != 0)[0]
    length_months = int(2 * float(np.mean(np.diff(zero_crossings)))) if len(zero_crossings) >= 2 else len(c)
    return {
        "phase": phase,
        "amplitude": amplitude,
        "length_months": length_months,
        "current_deviation": last,
    }
