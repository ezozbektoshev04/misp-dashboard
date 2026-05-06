"""Auto-generated policy recommendations.

Picks the N blocks with the largest negative gap to the national average for
the given region and emits one recommendation card per block (template from
`spec.RECOMMENDATIONS`). The card includes the region's actual block score
and gap to national so the recommendation feels grounded.
"""
from __future__ import annotations

import pandas as pd

from .index import BLOCK_IDS
from .spec import BLOCKS, RECOMMENDATIONS


def top_recommendations(
    scorecard: pd.DataFrame,
    nat_avg: pd.DataFrame,
    region_code: str,
    n: int = 3,
) -> list[dict]:
    """Return the N most-needed recommendations, ranked by region's gap to national.

    Each item: {block_id, block, region_score, national_score, gap, rec}.
    Negative gap = region weaker than national average → higher priority.
    """
    region_row = scorecard[scorecard["region_code"] == region_code].iloc[0]
    nat_lookup = nat_avg.set_index("block_id")["national_score"]

    gaps: list[tuple[str, float, float, float]] = []
    for bid in BLOCK_IDS:
        region_score = float(region_row[bid])
        national_score = float(nat_lookup[bid])
        gaps.append((bid, region_score, national_score, region_score - national_score))

    # Most negative gap first → most urgent.
    gaps.sort(key=lambda t: t[3])

    out: list[dict] = []
    for bid, region_score, national_score, gap in gaps[:n]:
        out.append({
            "block_id": bid,
            "block": next(b for b in BLOCKS if b["id"] == bid),
            "region_score": region_score,
            "national_score": national_score,
            "gap": gap,
            "rec": RECOMMENDATIONS[bid],
        })
    return out
