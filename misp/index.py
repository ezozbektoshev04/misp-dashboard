"""МИСП composite index calculation and tier classification."""
from __future__ import annotations

import pandas as pd

from .spec import BLOCKS, tier_of

BLOCK_IDS = [b["id"] for b in BLOCKS]
BLOCK_WEIGHTS = {b["id"]: b["weight"] for b in BLOCKS}


def composite(block_scores: dict) -> float:
    """Weighted composite from a {block_id: score} mapping (slide 8 weights)."""
    return sum(float(block_scores[bid]) * w for bid, w in BLOCK_WEIGHTS.items())


def latest_block_table(block_history: pd.DataFrame) -> pd.DataFrame:
    """Pivoted scorecard at the latest month: one row per region with I..VII + composite + tier."""
    latest_month = block_history["month"].max()
    latest = block_history[block_history["month"] == latest_month]
    pivot = latest.pivot(
        index=["region_code", "region_short", "region_name"],
        columns="block_id",
        values="score",
    )[BLOCK_IDS].reset_index()
    pivot["composite"] = pivot.apply(lambda r: composite({b: r[b] for b in BLOCK_IDS}), axis=1)
    tiers = pivot["composite"].apply(tier_of)
    pivot["tier_level"] = tiers.apply(lambda t: t["level"])
    pivot["tier_label"] = tiers.apply(lambda t: t["label"])
    pivot["tier_bg"] = tiers.apply(lambda t: t["bg"])
    pivot["tier_fg"] = tiers.apply(lambda t: t["fg"])
    return pivot.sort_values("composite", ascending=False).reset_index(drop=True)


def composite_history(block_history: pd.DataFrame) -> pd.DataFrame:
    """Long-format composite per region per month (also includes per-block columns)."""
    pivot = (
        block_history
        .pivot_table(
            index=["region_code", "region_short", "region_name", "month"],
            columns="block_id",
            values="score",
        )
        .reset_index()
    )
    pivot["composite"] = pivot.apply(lambda r: composite({b: r[b] for b in BLOCK_IDS}), axis=1)
    return pivot[["region_code", "region_short", "region_name", "month", "composite", *BLOCK_IDS]]


def national_block_average(block_history: pd.DataFrame) -> pd.DataFrame:
    """Latest-month national average per block (simple unweighted mean across regions)."""
    latest_month = block_history["month"].max()
    latest = block_history[block_history["month"] == latest_month]
    return (
        latest.groupby(["block_id", "block_short"], as_index=False)["score"]
        .mean()
        .rename(columns={"score": "national_score"})
        .sort_values("block_id", key=lambda s: s.map({b: i for i, b in enumerate(BLOCK_IDS)}))
        .reset_index(drop=True)
    )


def national_composite_history(block_history: pd.DataFrame) -> pd.DataFrame:
    """Monthly unweighted-mean national composite (for the headline KPI sparkline)."""
    hist = composite_history(block_history)
    return hist.groupby("month", as_index=False)["composite"].mean()
