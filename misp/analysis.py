"""Lightweight time-series analysis for the МИСП dashboard.

Currently: z-score anomaly detection on a region's monthly composite. Future:
HP-filter cycle decomposition, ARIMA / Prophet forecast (mockup View 4).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def detect_anomalies(series: pd.Series, threshold: float = 1.8) -> pd.Series:
    """Return a boolean Series flagging points whose |z-score| exceeds `threshold`.

    Uses the global mean ± std of the series. Returns all-False when std is 0
    (constant series). Threshold of 1.8 ≈ outside ~93% confidence — slightly
    looser than 2σ so prototype data flags a handful of points instead of zero.
    """
    if series.empty:
        return pd.Series([], dtype=bool, index=series.index)
    mean = float(series.mean())
    std = float(series.std(ddof=0))
    if std == 0:
        return pd.Series([False] * len(series), index=series.index)
    z = (series - mean) / std
    return z.abs() > threshold


def anomaly_records(months: pd.Series, values: pd.Series, threshold: float = 1.8) -> list[dict]:
    """Convenience: return list of {month, value, z_score, direction} for anomalies."""
    if values.empty:
        return []
    mean = float(values.mean())
    std = float(values.std(ddof=0))
    if std == 0:
        return []
    z = (values - mean) / std
    mask = z.abs() > threshold
    out: list[dict] = []
    for m, v, zv in zip(months[mask], values[mask], z[mask]):
        out.append({
            "month": m,
            "value": float(v),
            "z_score": float(zv),
            "direction": "high" if zv > 0 else "low",
        })
    return out
