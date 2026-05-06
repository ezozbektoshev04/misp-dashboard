"""Synthetic data generator for the МИСП prototype.

Produces two long-format DataFrames:
  - block_history: 24 monthly observations of each block score per region, anchored
    so that the latest month is close to the per-region targets in `spec.REGIONS`.
  - signals: 12 monthly observations of seven Early-Warning proxy indicators per
    region, with overrides on specific (region, indicator) pairs that reproduce
    the seven alerts shown in the View 1 mockup.

All randomness is seeded for reproducibility.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .spec import BLOCKS, DISTRICT_NAMES, MAHALLA_NAMES, REGIONS

BLOCK_HISTORY_START = "2020-01-01"
BLOCK_HISTORY_END = "2025-09-01"
SIGNAL_HISTORY_START = "2020-01-01"
SIGNAL_HISTORY_END = "2025-09-01"

SIGNAL_INDICATORS = [
    {"id": "electricity_yoy", "name": "Электр энергия ўсиши (й/й, %)",   "block_id": "I"},
    {"id": "entity_ratio",    "name": "Корхона рег./тугатилган нисбати", "block_id": "III"},
    {"id": "migration_bal",   "name": "Миграция баланси (киши)",         "block_id": "II"},
    {"id": "npl_pct",         "name": "НПЛ улуши (%)",                   "block_id": "VI"},
    {"id": "youth_unemp",     "name": "Ёш ишсизлик (%, 15–29)",          "block_id": "II"},
    {"id": "budget_exec",     "name": "Бюджет ижроси (улуш)",            "block_id": "VI"},
    {"id": "water_intensity", "name": "Сув сарфи (м³/1000 USD)",         "block_id": "VII"},
]


def generate_block_history(seed: int = 42) -> pd.DataFrame:
    """Monthly block score per (region, block) for the last 24 months.

    Trajectories converge on the anchor at the most recent month with a
    region-health-dependent slope, plus mild seasonality and noise.
    """
    rng = np.random.default_rng(seed)
    months = pd.date_range(BLOCK_HISTORY_START, BLOCK_HISTORY_END, freq="MS")
    n = len(months)
    rows = []
    for region in REGIONS:
        for bidx, block in enumerate(BLOCKS):
            anchor = float(region["anchor_blocks"][bidx])
            # Struggling regions (anchor low) trend down; strong regions trend up.
            # Smaller per-year drift since the series now spans ~5 years.
            if anchor < 35:
                slope_per_year = -rng.uniform(1.0, 3.0)
            elif anchor > 65:
                slope_per_year = rng.uniform(0.8, 2.5)
            else:
                slope_per_year = rng.normal(0, 1.5)
            for i, month in enumerate(months):
                months_back = (n - 1) - i
                base = anchor - slope_per_year * (months_back / 12.0)
                season = 1.2 * np.sin(2 * np.pi * month.month / 12)
                noise = rng.normal(0, 1.1)
                # The latest month gets less noise so it stays near the anchor.
                if i == n - 1:
                    noise *= 0.3
                score = float(np.clip(base + season + noise, 0.0, 100.0))
                rows.append({
                    "region_code": region["code"],
                    "region_short": region["short"],
                    "region_name": region["name"],
                    "block_id": block["id"],
                    "block_idx": bidx,
                    "block_short": block["short"],
                    "month": month,
                    "score": score,
                })
    return pd.DataFrame(rows)


def _signal_baseline(indicator_id: str, composite_anchor: float, rng) -> float:
    """Baseline value for a signal indicator, scaled by region health.

    composite_anchor: weighted sum of the region's block anchors (≈ its current
    composite). Higher = healthier region.
    """
    health = (composite_anchor - 50) / 50  # ~ -1..+1
    j = lambda s: rng.normal(0, s)         # tiny per-region jitter
    if indicator_id == "electricity_yoy":
        return 3.5 + 1.5 * health + j(0.5)
    if indicator_id == "entity_ratio":
        return 1.35 + 0.30 * health + j(0.05)
    if indicator_id == "migration_bal":
        return 1500 * health + j(400)        # negative for poor regions, positive for strong
    if indicator_id == "npl_pct":
        return 6.5 - 1.6 * health + j(0.4)   # higher for poor regions
    if indicator_id == "youth_unemp":
        return 17.5 - 2.5 * health + j(0.6)  # higher for poor regions
    if indicator_id == "budget_exec":
        return 0.96 + 0.02 * health + j(0.01)
    if indicator_id == "water_intensity":
        return 400 - 100 * health + j(20)    # higher for water-stressed regions
    return 0.0


# Per-region overrides for the latest-month value, reproducing the seven mockup
# alerts plus a richer set so the dashboard demonstrates broader regional
# stress. Total: ~13 alerts across ~10 regions, spanning all severity levels.
LATEST_OVERRIDES = {
    "electricity_yoy": {"KK": -8.2},                                # severity 4 (3-month decline)
    "entity_ratio":    {"SI": 0.7, "KH": 0.85},                     # severity 4 (entity ratio < 1.0)
    "migration_bal":   {"KK": -12400, "SU": -7000},                 # severity 4 (large negative migration)
    "npl_pct":         {"KH": 13.2, "SA": 11.8, "JI": 11.0},        # severity 3 (NPL > 10%)
    "youth_unemp":     {"SU": 24.1, "AN": 23.5},                    # severity 3 (youth unemp > 22%)
    "budget_exec":     {"QA": 0.82, "BU": 0.81},                    # severity 2 (budget < 85%)
    "water_intensity": {"NV": 680},                                  # severity 2 (water intensity > 600)
}

# Per-month volatility for each indicator.
SIGNAL_NOISE = {
    "electricity_yoy": 1.0,
    "entity_ratio":    0.10,
    "migration_bal":   500,
    "npl_pct":         0.4,
    "youth_unemp":     0.6,
    "budget_exec":     0.02,
    "water_intensity": 25,
}


def generate_signal_indicators(seed: int = 42) -> pd.DataFrame:
    """Monthly value per (region, signal indicator) covering the full block-history span."""
    rng = np.random.default_rng(seed + 1)
    months = pd.date_range(SIGNAL_HISTORY_START, SIGNAL_HISTORY_END, freq="MS")
    n = len(months)
    block_w = {b["id"]: b["weight"] for b in BLOCKS}
    rows = []
    for region in REGIONS:
        composite_anchor = sum(
            region["anchor_blocks"][i] * block_w[BLOCKS[i]["id"]] for i in range(7)
        )
        for ind in SIGNAL_INDICATORS:
            base = _signal_baseline(ind["id"], composite_anchor, rng)
            noise = SIGNAL_NOISE[ind["id"]]
            series = base + rng.normal(0, noise, n)

            # KK electricity: enforce three consecutive months of negative growth ending at -8.2.
            if ind["id"] == "electricity_yoy" and region["code"] == "KK":
                series[-3:] = [-2.0, -5.0, -8.2]
            else:
                override = LATEST_OVERRIDES.get(ind["id"], {}).get(region["code"])
                if override is not None:
                    series[-1] = override

            for i, month in enumerate(months):
                rows.append({
                    "region_code": region["code"],
                    "region_short": region["short"],
                    "region_name": region["name"],
                    "indicator_id": ind["id"],
                    "indicator_name": ind["name"],
                    "block_id": ind["block_id"],
                    "month": month,
                    "value": float(series[i]),
                })
    return pd.DataFrame(rows)


def _composite_anchor(region: dict) -> float:
    return sum(region["anchor_blocks"][i] * BLOCKS[i]["weight"] for i in range(7))


def _district_score(composite_anchor: float, d_idx: int) -> int:
    return max(15, min(95, round(composite_anchor + (((d_idx * 37 + composite_anchor) % 30) - 15))))


def _mahalla_score(district_score: int, m_idx: int) -> int:
    return max(10, min(98, round(district_score + (((m_idx * 23 + district_score) % 22) - 11))))


def generate_district_data() -> pd.DataFrame:
    """District-level composite scores per region.

    Uses the deterministic formula from the View 2 mockup so districts cluster
    plausibly around the region's anchor composite. 14 districts per region.
    """
    rows = []
    for region in REGIONS:
        anchor = _composite_anchor(region)
        for d_idx, name in enumerate(DISTRICT_NAMES):
            rows.append({
                "region_code": region["code"],
                "region_short": region["short"],
                "region_name": region["name"],
                "district_idx": d_idx,
                "district_name": name,
                "composite": float(_district_score(anchor, d_idx)),
            })
    return pd.DataFrame(rows)


def generate_mahalla_data() -> pd.DataFrame:
    """Mahalla-level composite scores per (region, district).

    Third drill-down level. Same deterministic clustering: each mahalla score
    sits within ±11 of its parent district's score.
    """
    rows = []
    for region in REGIONS:
        anchor = _composite_anchor(region)
        for d_idx, d_name in enumerate(DISTRICT_NAMES):
            d_score = _district_score(anchor, d_idx)
            for m_idx, m_name in enumerate(MAHALLA_NAMES):
                rows.append({
                    "region_code": region["code"],
                    "region_short": region["short"],
                    "district_idx": d_idx,
                    "district_name": d_name,
                    "mahalla_idx": m_idx,
                    "mahalla_name": m_name,
                    "composite": float(_mahalla_score(d_score, m_idx)),
                })
    return pd.DataFrame(rows)
