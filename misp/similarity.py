"""Region-similarity + barriers/opportunities derivation.

`similar_regions(scorecard, region_code, k)` — k-nearest-neighbour search on
the 7-block score vector (Euclidean). Used by the View 3 "Ўхшаш вилоятлар"
panel.

`barriers_and_opportunities(scorecard, nat_avg, alerts, region_code)` —
auto-derived insight lists. Barriers come from blocks where the region
underperforms the national average + active high-severity alerts.
Opportunities come from blocks where the region overperforms.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .index import BLOCK_IDS
from .spec import BLOCKS


def similar_regions(scorecard: pd.DataFrame, region_code: str, k: int = 5) -> list[dict]:
    """Top-k regions whose 7-block profile is closest (Euclidean) to `region_code`.

    Each item: {region_code, region_name, region_short, distance, composite, gap}.
    Sorted by ascending distance (closest first).
    """
    target_row = scorecard[scorecard["region_code"] == region_code]
    if target_row.empty:
        return []
    target = target_row.iloc[0]
    target_vec = np.array([float(target[bid]) for bid in BLOCK_IDS])
    target_composite = float(target["composite"])

    others = scorecard[scorecard["region_code"] != region_code]
    out: list[dict] = []
    for _, row in others.iterrows():
        vec = np.array([float(row[bid]) for bid in BLOCK_IDS])
        out.append({
            "region_code": str(row["region_code"]),
            "region_name": str(row["region_name"]),
            "region_short": str(row["region_short"]),
            "distance": float(np.linalg.norm(target_vec - vec)),
            "composite": float(row["composite"]),
            "gap": float(row["composite"]) - target_composite,
        })
    out.sort(key=lambda d: d["distance"])
    return out[:k]


def barriers_and_opportunities(
    scorecard: pd.DataFrame,
    nat_avg: pd.DataFrame,
    alerts: pd.DataFrame,
    region_code: str,
) -> tuple[list[dict], list[dict]]:
    """Derive (barriers, opportunities) lists for a region.

    Barriers: blocks with the largest negative gap to national average (≤ −2 pts)
    plus the region's active level-3+ alerts. Capped at 4 items.

    Opportunities: blocks with the largest positive gap (≥ +2 pts). Capped at 4.
    """
    target = scorecard[scorecard["region_code"] == region_code].iloc[0]
    region_short = str(target["region_short"])
    nat_lookup = nat_avg.set_index("block_id")["national_score"]

    block_gaps = []
    for bid in BLOCK_IDS:
        block = next(b for b in BLOCKS if b["id"] == bid)
        score = float(target[bid])
        gap = score - float(nat_lookup[bid])
        block_gaps.append({"block": block, "score": score, "gap": gap})

    weakest = sorted(block_gaps, key=lambda g: g["gap"])[:3]
    strongest = sorted(block_gaps, key=lambda g: -g["gap"])[:3]

    barriers: list[dict] = []
    for g in weakest:
        if g["gap"] <= -2.0:
            barriers.append({
                "title": f"{g['block']['id']}. {g['block']['name']}",
                "detail": f"{g['score']:.0f} балл · миллий ўртамага {g['gap']:+.1f} пункт",
                "severity": "high" if g["gap"] <= -8 else "medium",
            })

    if not alerts.empty:
        region_alerts = alerts[alerts["region"] == region_short]
        for _, alert in region_alerts.iterrows():
            if int(alert["severity"]) >= 3:
                barriers.append({
                    "title": str(alert["indicator"]),
                    "detail": str(alert["detail"]),
                    "severity": "high",
                })

    opportunities: list[dict] = []
    for g in strongest:
        if g["gap"] >= 2.0:
            opportunities.append({
                "title": f"{g['block']['id']}. {g['block']['name']}",
                "detail": f"{g['score']:.0f} балл · миллий ўртамага {g['gap']:+.1f} пункт",
                "severity": "high" if g["gap"] >= 8 else "medium",
            })

    return barriers[:4], opportunities[:4]
