"""Early-warning alert engine implementing the proxy rules from PPTX slide 9.

Severity:
  4 = crisis (red)    — slide 9 level 4 / level 3 acute proxy triggers
  3 = warning (orange) — threshold breach
  2 = watch (gold)    — soft breach
"""
from __future__ import annotations

import pandas as pd

from .spec import REGIONS

SEVERITY_COLOR = {4: "#DC2626", 3: "#EA580C", 2: "#C8922A"}
SEVERITY_LABEL = {4: "4-даража", 3: "3-даража", 2: "2-даража"}


def _latest(signals: pd.DataFrame, region_code: str, indicator_id: str, n: int = 1) -> pd.Series:
    sub = signals[(signals["region_code"] == region_code) & (signals["indicator_id"] == indicator_id)]
    return sub.sort_values("month").tail(n)["value"]


def evaluate_alerts(signals: pd.DataFrame) -> pd.DataFrame:
    """Run EWS rules over the signal indicators. Returns one row per active alert."""
    alerts: list[dict] = []
    for region in REGIONS:
        rc, rn = region["code"], region["short"]

        elec = _latest(signals, rc, "electricity_yoy", 3)
        if len(elec) == 3 and (elec < 0).all():
            alerts.append({"region": rn, "indicator": "Электр энергия", "severity": 4,
                           "detail": f"3 ой кетма-кет {elec.iloc[-1]:+.1f}%"})

        ratio = _latest(signals, rc, "entity_ratio", 1)
        if len(ratio) and ratio.iloc[-1] < 1.0:
            alerts.append({"region": rn, "indicator": "Корхоналар", "severity": 4,
                           "detail": f"Рег./тугатилган = {ratio.iloc[-1]:.2f}"})

        mig = _latest(signals, rc, "migration_bal", 1)
        if len(mig) and mig.iloc[-1] < -5000:
            v = int(mig.iloc[-1])
            alerts.append({"region": rn, "indicator": "Миграция", "severity": 4,
                           "detail": f"Манфий баланс: {v:,}".replace(",", " ")})

        npl = _latest(signals, rc, "npl_pct", 1)
        if len(npl) and npl.iloc[-1] > 10.0:
            alerts.append({"region": rn, "indicator": "НПЛ", "severity": 3,
                           "detail": f"{npl.iloc[-1]:.1f}% (чегара: 10%)"})

        yu = _latest(signals, rc, "youth_unemp", 1)
        if len(yu) and yu.iloc[-1] > 22.0:
            alerts.append({"region": rn, "indicator": "Ёш ишсизлик", "severity": 3,
                           "detail": f"{yu.iloc[-1]:.1f}% (чегара: 22%)"})

        be = _latest(signals, rc, "budget_exec", 1)
        if len(be) and be.iloc[-1] < 0.85:
            shortfall = (1 - be.iloc[-1]) * 100
            alerts.append({"region": rn, "indicator": "Бюджет", "severity": 2,
                           "detail": f"Режадан {shortfall:.0f}% кам ижро"})

        wi = _latest(signals, rc, "water_intensity", 1)
        if len(wi) and wi.iloc[-1] > 600:
            alerts.append({"region": rn, "indicator": "Сув сарфи", "severity": 2,
                           "detail": f"{int(wi.iloc[-1])} м³/1000 USD"})

    df = pd.DataFrame(alerts, columns=["region", "indicator", "severity", "detail"])
    if df.empty:
        return df
    df["color"] = df["severity"].map(SEVERITY_COLOR)
    df["severity_label"] = df["severity"].map(SEVERITY_LABEL)
    return df.sort_values(["severity", "region"], ascending=[False, True]).reset_index(drop=True)
