"""Plotly figures for the МИСП dashboard.

All charts share a shared font sizing (≥13px) and styled hover labels so
the dashboard stays legible without zooming.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from .index import BLOCK_IDS
from .spec import BLOCKS, REGIONS

BLOCK_LABELS = [f"{b['id']}. {b['short']}" for b in BLOCKS]
BLOCK_COLORS = [b["color"] for b in BLOCKS]

_BG = "#ffffff"
_AXIS_COLOR = "#334155"
_GRID_COLOR = "rgba(15,23,42,0.07)"
_FONT_FAMILY = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"

_HOVER = dict(
    bgcolor="#ffffff",
    bordercolor="#1B3A6B",
    font=dict(size=13, family=_FONT_FAMILY, color="#1E293B"),
)


def radar_chart(block_history: pd.DataFrame, region_code: str | None) -> go.Figure:
    """7-block radar: current quarter (3-month mean) vs previous quarter.

    `region_code=None` → national average across all 14 regions per block.
    `region_code="SA"` (any code) → that region's profile.
    """
    months = sorted(block_history["month"].unique())
    cur_months = months[-3:]
    prev_months = months[-6:-3]

    if region_code is None:
        sub = block_history
    else:
        sub = block_history[block_history["region_code"] == region_code]

    cur = sub[sub["month"].isin(cur_months)].groupby("block_id")["score"].mean().reindex(BLOCK_IDS)
    prev = sub[sub["month"].isin(prev_months)].groupby("block_id")["score"].mean().reindex(BLOCK_IDS)

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=cur.tolist() + [cur.iloc[0]],
        theta=BLOCK_LABELS + [BLOCK_LABELS[0]],
        fill="toself", name="Жорий чорак",
        line=dict(color="#028090", width=3),
        fillcolor="rgba(2,128,144,0.22)",
        marker=dict(size=7, color="#028090"),
        hovertemplate="<b>%{theta}</b><br>Балл: %{r:.0f}/100<extra>Жорий чорак</extra>",
    ))
    fig.add_trace(go.Scatterpolar(
        r=prev.tolist() + [prev.iloc[0]],
        theta=BLOCK_LABELS + [BLOCK_LABELS[0]],
        fill="toself", name="Олдинги чорак",
        line=dict(color="#1B3A6B", width=2, dash="dash"),
        fillcolor="rgba(27,58,107,0.06)",
        marker=dict(size=5, color="#1B3A6B"),
        hovertemplate="<b>%{theta}</b><br>Балл: %{r:.0f}/100<extra>Олдинги чорак</extra>",
    ))
    # National-average overlay — only when a specific region is selected.
    # Lets users see the region against the national mean alongside its own
    # quarter-over-quarter comparison (matches View 3 mockup's 3-series radar).
    if region_code is not None:
        nat_cur = (
            block_history[block_history["month"].isin(cur_months)]
            .groupby("block_id")["score"].mean().reindex(BLOCK_IDS)
        )
        fig.add_trace(go.Scatterpolar(
            r=nat_cur.tolist() + [nat_cur.iloc[0]],
            theta=BLOCK_LABELS + [BLOCK_LABELS[0]],
            mode="lines", name="Миллий ўртама",
            line=dict(color="#94A3B8", width=1.5, dash="dot"),
            hovertemplate="<b>%{theta}</b><br>Балл: %{r:.0f}/100<extra>Миллий ўртама</extra>",
        ))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], tickvals=[20, 40, 60, 80, 100],
                            showticklabels=False,
                            gridcolor=_GRID_COLOR, linecolor="rgba(0,0,0,0.04)"),
            angularaxis=dict(tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                              gridcolor=_GRID_COLOR),
            bgcolor=_BG,
        ),
        showlegend=True, height=380,
        margin=dict(l=80, r=80, t=30, b=70),
        legend=dict(orientation="h", y=-0.10, x=0.5, xanchor="center",
                    font=dict(size=13, family=_FONT_FAMILY, color=_AXIS_COLOR)),
        paper_bgcolor=_BG,
        hoverlabel=_HOVER,
    )
    return fig


def trend_chart(comp_hist: pd.DataFrame) -> go.Figure:
    """12-month trend lines for top-3 and bottom-3 regions by current composite."""
    months = sorted(comp_hist["month"].unique())[-12:]
    latest = comp_hist[comp_hist["month"] == months[-1]].sort_values("composite", ascending=False)
    top = latest.head(3)["region_code"].tolist()
    bot = latest.tail(3)["region_code"].tolist()

    fig = go.Figure()
    region_short = {r["code"]: r["short"] for r in REGIONS}
    top_palette = ["#028090", "#0F766E", "#16A34A"]
    bot_palette = ["#DC2626", "#B91C1C", "#7F1D1D"]

    for code, color in zip(top, top_palette):
        s = comp_hist[(comp_hist["region_code"] == code) & (comp_hist["month"].isin(months))].sort_values("month")
        fig.add_trace(go.Scatter(
            x=s["month"], y=s["composite"], mode="lines+markers",
            name=region_short[code],
            line=dict(color=color, width=3),
            marker=dict(size=6, color=color),
            hovertemplate=f"<b>{region_short[code]}</b><br>%{{x|%b %Y}}<br>МИСП: %{{y:.1f}}<extra></extra>",
        ))
    for code, color in zip(bot, bot_palette):
        s = comp_hist[(comp_hist["region_code"] == code) & (comp_hist["month"].isin(months))].sort_values("month")
        fig.add_trace(go.Scatter(
            x=s["month"], y=s["composite"], mode="lines+markers",
            name=region_short[code],
            line=dict(color=color, width=2.5, dash="dash"),
            marker=dict(size=5, color=color),
            hovertemplate=f"<b>{region_short[code]}</b><br>%{{x|%b %Y}}<br>МИСП: %{{y:.1f}}<extra></extra>",
        ))
    fig.update_layout(
        height=340, margin=dict(l=60, r=20, t=20, b=70),
        legend=dict(orientation="h", y=-0.22, x=0.5, xanchor="center",
                    font=dict(size=13, family=_FONT_FAMILY, color=_AXIS_COLOR)),
        yaxis=dict(range=[0, 100], gridcolor=_GRID_COLOR,
                   tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   title=dict(text="МИСП балл (0–100)",
                              font=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY))),
        xaxis=dict(gridcolor=_GRID_COLOR,
                   tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   tickformat="%b<br>%Y"),
        plot_bgcolor=_BG, paper_bgcolor=_BG,
        hoverlabel=_HOVER,
        hovermode="x unified",
    )
    return fig


def region_trend_chart(comp_hist: pd.DataFrame, region_code: str) -> go.Figure:
    """12-month composite trend: selected region vs national mean, with anomaly dots overlaid."""
    from .analysis import detect_anomalies

    months = sorted(comp_hist["month"].unique())[-12:]
    region_short = next(r["short"] for r in REGIONS if r["code"] == region_code)
    sub = (comp_hist[(comp_hist["region_code"] == region_code) & (comp_hist["month"].isin(months))]
           .sort_values("month").reset_index(drop=True))
    nat = (comp_hist[comp_hist["month"].isin(months)]
           .groupby("month", as_index=False)["composite"].mean())

    anomaly_mask = detect_anomalies(sub["composite"], threshold=1.5)
    anomaly_x = sub.loc[anomaly_mask, "month"].tolist()
    anomaly_y = sub.loc[anomaly_mask, "composite"].tolist()

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=sub["month"], y=sub["composite"], mode="lines+markers",
        name=region_short,
        line=dict(color="#028090", width=3),
        marker=dict(size=7, color="#028090"),
        hovertemplate=f"<b>{region_short}</b><br>%{{x|%b %Y}}<br>МИСП: %{{y:.1f}}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=nat["month"], y=nat["composite"], mode="lines+markers",
        name="Миллий ўртама",
        line=dict(color="#94A3B8", width=2, dash="dash"),
        marker=dict(size=5, color="#94A3B8"),
        hovertemplate="<b>Миллий ўртама</b><br>%{x|%b %Y}<br>МИСП: %{y:.1f}<extra></extra>",
    ))
    if anomaly_x:
        fig.add_trace(go.Scatter(
            x=anomaly_x, y=anomaly_y, mode="markers",
            name=f"Аномалия (>1.5σ)",
            marker=dict(size=15, color="rgba(220,38,38,0.55)",
                        line=dict(color="#DC2626", width=2), symbol="circle"),
            hovertemplate="<b>Аномалия</b><br>%{x|%b %Y}<br>МИСП: %{y:.1f}<extra></extra>",
        ))
    fig.update_layout(
        height=340, margin=dict(l=60, r=20, t=20, b=70),
        legend=dict(orientation="h", y=-0.22, x=0.5, xanchor="center",
                    font=dict(size=13, family=_FONT_FAMILY, color=_AXIS_COLOR)),
        yaxis=dict(range=[0, 100], gridcolor=_GRID_COLOR,
                   tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   title=dict(text="МИСП балл (0–100)",
                              font=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY))),
        xaxis=dict(gridcolor=_GRID_COLOR,
                   tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   tickformat="%b<br>%Y"),
        plot_bgcolor=_BG, paper_bgcolor=_BG,
        hoverlabel=_HOVER,
        hovermode="x unified",
    )
    return fig


def region_block_bar_chart(scorecard: pd.DataFrame, nat_avg: pd.DataFrame, region_code: str) -> go.Figure:
    """Region's 7 block scores vs national average — grouped horizontal bars."""
    region_row = scorecard[scorecard["region_code"] == region_code].iloc[0]
    region_scores = [float(region_row[bid]) for bid in BLOCK_IDS]
    nat_scores = (nat_avg.set_index("block_id").reindex(BLOCK_IDS)["national_score"]).tolist()
    region_short = next(r["short"] for r in REGIONS if r["code"] == region_code)
    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=BLOCK_LABELS, x=region_scores, orientation="h", name=region_short,
        marker=dict(color="#028090"),
        text=[f"{v:.0f}" for v in region_scores],
        textposition="outside",
        textfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
        hovertemplate=f"<b>{region_short}</b><br>%{{y}}<br>Балл: %{{x:.1f}}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        y=BLOCK_LABELS, x=nat_scores, orientation="h", name="Миллий ўртама",
        marker=dict(color="#CBD5E1"),
        text=[f"{v:.0f}" for v in nat_scores],
        textposition="outside",
        textfont=dict(size=12, color=_AXIS_COLOR, family=_FONT_FAMILY),
        hovertemplate="<b>Миллий ўртама</b><br>%{y}<br>Балл: %{x:.1f}<extra></extra>",
    ))
    fig.update_layout(
        height=340, margin=dict(l=10, r=50, t=20, b=70), barmode="group",
        legend=dict(orientation="h", y=-0.20, x=0.5, xanchor="center",
                    font=dict(size=13, family=_FONT_FAMILY, color=_AXIS_COLOR)),
        xaxis=dict(range=[0, 110], gridcolor=_GRID_COLOR,
                   tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   title=dict(text="Балл (0–100)",
                              font=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY))),
        yaxis=dict(tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   autorange="reversed"),
        plot_bgcolor=_BG, paper_bgcolor=_BG,
        hoverlabel=_HOVER,
    )
    return fig


def historical_chart(
    months,
    values,
    trend,
    forecast_mean,
    forecast_lo,
    forecast_hi,
    anom_high_x,
    anom_high_y,
    anom_low_x,
    anom_low_y,
    y_axis_title: str = "",
    display_mode: str = "full",
) -> go.Figure:
    """View 4 main chart with display-mode toggle.

    `display_mode`:
      * `full`      — raw + HP-filter trend + 6-month forecast + anomalies (default)
      * `fact`      — raw data only (no trend, no forecast, no anomalies)
      * `anomalies` — raw data + anomaly markers (no trend, no forecast)

    Anomalies are split into **high** (red) and **low** (purple) markers,
    matching the View 4 mockup legend.
    """
    months = pd.to_datetime(list(months))
    last = months[-1]
    fc_periods = len(forecast_mean)
    fc_months = pd.date_range(last + pd.DateOffset(months=1), periods=fc_periods, freq="MS")
    fig = go.Figure()

    show_forecast = display_mode == "full"
    show_trend = display_mode == "full"
    show_anomalies = display_mode in ("full", "anomalies")

    # Forecast confidence band — full mode only
    if show_forecast:
        fig.add_trace(go.Scatter(
            x=list(fc_months) + list(fc_months[::-1]),
            y=list(forecast_hi) + list(forecast_lo[::-1]),
            fill="toself", fillcolor="rgba(124,58,237,0.13)",
            line=dict(color="rgba(0,0,0,0)"),
            name="Ишонч интервали", hoverinfo="skip", showlegend=True,
        ))
    # Raw data — always
    fig.add_trace(go.Scatter(
        x=months, y=list(values), mode="lines+markers",
        name="Хом маълумот",
        line=dict(color="#028090", width=1.6),
        marker=dict(size=4, color="#028090"),
        hovertemplate="%{x|%b %Y}<br>" + (y_axis_title or "Қиймат") + ": %{y:.2f}<extra></extra>",
    ))
    # HP filter trend — full mode only
    if show_trend:
        fig.add_trace(go.Scatter(
            x=months, y=list(trend), mode="lines",
            name="HP filter тренди",
            line=dict(color="#1B3A6B", width=2.6),
            hovertemplate="%{x|%b %Y}<br>Тренд: %{y:.2f}<extra></extra>",
        ))
    # Forecast — full mode only
    if show_forecast:
        fig.add_trace(go.Scatter(
            x=fc_months, y=list(forecast_mean), mode="lines+markers",
            name="ML прогноз",
            line=dict(color="#7C3AED", width=2.5, dash="dash"),
            marker=dict(size=6, color="#7C3AED"),
            hovertemplate="%{x|%b %Y}<br>Прогноз: %{y:.2f}<extra></extra>",
        ))
    # Anomalies — full or anomalies-only mode; split high vs low
    if show_anomalies and anom_high_x:
        fig.add_trace(go.Scatter(
            x=list(anom_high_x), y=list(anom_high_y), mode="markers",
            name="Юқори аномалия",
            marker=dict(size=15, color="rgba(220,38,38,0.55)",
                        line=dict(color="#DC2626", width=2), symbol="circle"),
            hovertemplate="<b>Юқори аномалия</b><br>%{x|%b %Y}<br>%{y:.2f}<extra></extra>",
        ))
    if show_anomalies and anom_low_x:
        fig.add_trace(go.Scatter(
            x=list(anom_low_x), y=list(anom_low_y), mode="markers",
            name="Паст аномалия",
            marker=dict(size=15, color="rgba(124,58,237,0.55)",
                        line=dict(color="#7C3AED", width=2), symbol="circle"),
            hovertemplate="<b>Паст аномалия</b><br>%{x|%b %Y}<br>%{y:.2f}<extra></extra>",
        ))
    fig.update_layout(
        height=420, margin=dict(l=70, r=30, t=20, b=80),
        legend=dict(orientation="h", y=-0.18, x=0.5, xanchor="center",
                    font=dict(size=12, family=_FONT_FAMILY, color=_AXIS_COLOR)),
        yaxis=dict(gridcolor=_GRID_COLOR,
                   tickfont=dict(size=12, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   title=dict(text=y_axis_title,
                              font=dict(size=12, color=_AXIS_COLOR, family=_FONT_FAMILY))),
        xaxis=dict(gridcolor=_GRID_COLOR,
                   tickfont=dict(size=12, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   tickformat="%b<br>%Y"),
        plot_bgcolor=_BG, paper_bgcolor=_BG,
        hoverlabel=_HOVER, hovermode="x unified",
    )
    return fig


def cycle_chart(months, cycle) -> go.Figure:
    """HP-filter cycle component as a bar series (positive=above trend, negative=below)."""
    months = pd.to_datetime(list(months))
    cycle = list(cycle)
    colors = ["rgba(22,163,74,0.75)" if v >= 0 else "rgba(220,38,38,0.75)" for v in cycle]
    fig = go.Figure(go.Bar(
        x=months, y=cycle, marker=dict(color=colors), name="Цикл оғиш",
        hovertemplate="%{x|%b %Y}<br>Цикл: %{y:+.2f}<extra></extra>",
    ))
    fig.update_layout(
        height=200, margin=dict(l=60, r=30, t=10, b=40), showlegend=False,
        yaxis=dict(gridcolor=_GRID_COLOR,
                   tickfont=dict(size=11, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   zeroline=True, zerolinecolor="rgba(0,0,0,0.18)"),
        xaxis=dict(tickfont=dict(size=10, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   tickformat="%Y", showgrid=False),
        plot_bgcolor=_BG, paper_bgcolor=_BG,
        hoverlabel=_HOVER,
    )
    return fig


def block_bar_chart(nat_avg: pd.DataFrame) -> go.Figure:
    """Horizontal bar of national-average block scores at the latest month."""
    order = {b["id"]: i for i, b in enumerate(BLOCKS)}
    nat_avg = nat_avg.sort_values("block_id", key=lambda s: s.map(order))
    fig = go.Figure(go.Bar(
        y=BLOCK_LABELS, x=nat_avg["national_score"], orientation="h",
        marker=dict(color=BLOCK_COLORS),
        text=[f"{v:.0f}" for v in nat_avg["national_score"]],
        textposition="outside",
        textfont=dict(size=14, color=_AXIS_COLOR, family=_FONT_FAMILY),
        hovertemplate="<b>%{y}</b><br>Миллий ўртама: %{x:.1f}/100<extra></extra>",
    ))
    fig.update_layout(
        height=340, margin=dict(l=10, r=50, t=20, b=60), showlegend=False,
        xaxis=dict(range=[0, 110], gridcolor=_GRID_COLOR,
                   tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   title=dict(text="Балл (0–100)",
                              font=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY))),
        yaxis=dict(tickfont=dict(size=13, color=_AXIS_COLOR, family=_FONT_FAMILY),
                   autorange="reversed"),
        plot_bgcolor=_BG, paper_bgcolor=_BG,
        hoverlabel=_HOVER,
    )
    return fig
