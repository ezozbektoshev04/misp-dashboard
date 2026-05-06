"""МИСП — Executive Summary with three-level drill-down + multi-period filter.

URL state drives the spatial view; year/quarter selectboxes drive the temporal cutoff:
  /                           → national (14 regions)
  /?region=SA                 → region detail (14 districts/туман)
  /?region=SA&district=0      → district detail (12 mahallas)

The year + quarter selectboxes (under the navy header) re-scope every KPI,
chart, scorecard, alert, and recommendation to the data available up to the
last month of the selected quarter. State persists across reruns via
`st.session_state`.
"""
from __future__ import annotations

import urllib.parse

import pandas as pd
import streamlit as st

from misp import analysis, charts, historical, passport, recs as recs_module, similarity, ui
from misp.alerts import evaluate_alerts
from misp.data import (
    generate_block_history,
    generate_district_data,
    generate_mahalla_data,
    generate_signal_indicators,
)
from misp.index import composite_history, latest_block_table, national_block_average
from misp.spec import BLOCKS, DISTRICT_NAMES, MAHALLA_NAMES, REGIONS

st.set_page_config(page_title="МИСП — Минтақавий иқтисодий соғлиқ", layout="wide", page_icon="📊")
ui.inject_css()

# ---------- URL-driven spatial state ----------

VALID_REGION_CODES = {r["code"] for r in REGIONS}
selected_region: str | None = st.query_params.get("region")
if selected_region not in VALID_REGION_CODES:
    selected_region = None

selected_district_idx: int | None = None
selected_mahalla_idx: int | None = None
if selected_region is not None:
    raw = st.query_params.get("district")
    if raw is not None:
        try:
            i = int(raw)
            if 0 <= i < len(DISTRICT_NAMES):
                selected_district_idx = i
        except (ValueError, TypeError):
            pass
    if selected_district_idx is not None:
        raw_m = st.query_params.get("mahalla")
        if raw_m is not None:
            try:
                mi = int(raw_m)
                if 0 <= mi < len(MAHALLA_NAMES):
                    selected_mahalla_idx = mi
            except (ValueError, TypeError):
                pass


# ---------- Data + temporal filter ----------

@st.cache_data(show_spinner=False)
def load_data():
    return (
        generate_block_history(),
        generate_signal_indicators(),
        generate_district_data(),
        generate_mahalla_data(),
    )


block_hist_full, signals_full, districts, mahallas = load_data()

YEAR_OPTIONS = sorted(set(block_hist_full["month"].dt.year.tolist()))[1:]  # skip 2020 (start year)
QUARTER_OPTIONS = ["I", "II", "III", "IV"]
QUARTER_END_MONTH = {"I": 3, "II": 6, "III": 9, "IV": 12}
DATA_MAX_MONTH = block_hist_full["month"].max()


# ---------- Read year/quarter from URL (set by the native selectboxes in the header) ----------

try:
    selected_year = int(st.query_params.get("year", str(YEAR_OPTIONS[-1])))
    if selected_year not in YEAR_OPTIONS:
        selected_year = YEAR_OPTIONS[-1]
except (ValueError, TypeError):
    selected_year = YEAR_OPTIONS[-1]

selected_quarter = st.query_params.get("quarter", "III")
if selected_quarter not in QUARTER_OPTIONS:
    selected_quarter = "III"

VALID_BLOCK_IDS = {b["id"] for b in BLOCKS}
selected_block: str | None = st.query_params.get("block")
if selected_block not in VALID_BLOCK_IDS:
    selected_block = None

# View routing — `?view=historical` opens View 4 (historical analysis).
selected_view: str = "historical" if st.query_params.get("view") == "historical" else "executive"

# Historical-view indicator selection (View 4)
HISTORICAL_INDICATOR_IDS = {ind[0] for ind in ui.HISTORICAL_INDICATORS}
selected_indicator: str = st.query_params.get("indicator", "npl_pct")
if selected_indicator not in HISTORICAL_INDICATOR_IDS:
    selected_indicator = "npl_pct"

# Historical-view extras matching the View 4 mockup header.
RANGE_OPTIONS = {"1y": "1 йиллик", "3y": "3 йиллик", "5y": "5 йиллик (2021–2025)",
                  "10y": "10 йиллик", "all": "Барчаси"}
GRAN_OPTIONS = {"month": "Ой", "quarter": "Чорак", "year": "Йил"}
DISPLAY_OPTIONS = {"full": "Тренд + Прогноз", "fact": "Фақат факт", "anomalies": "Аномалиялар"}

selected_range: str = st.query_params.get("range", "5y")
if selected_range not in RANGE_OPTIONS:
    selected_range = "5y"

selected_gran: str = st.query_params.get("gran", "month")
if selected_gran not in GRAN_OPTIONS:
    selected_gran = "month"

selected_display: str = st.query_params.get("display", "full")
if selected_display not in DISPLAY_OPTIONS:
    selected_display = "full"


# ---------- Page chrome (subtitle differs by view path) ----------

if selected_region is None:
    page_subtitle = None
elif selected_district_idx is None:
    region_obj = next(r for r in REGIONS if r["code"] == selected_region)
    page_subtitle = f"Вилоят профили · {region_obj['name']}"
else:
    region_obj = next(r for r in REGIONS if r["code"] == selected_region)
    district_row = districts[
        (districts["region_code"] == selected_region)
        & (districts["district_idx"] == selected_district_idx)
    ].iloc[0]
    page_subtitle = f"Туман профили · {region_obj['name']} > {district_row['district_name']}"


# ---------- Render navy header (title + 3 native <select> chips) ----------

historical_chips = None
if selected_view == "historical":
    historical_chips = [
        {"param": "range", "label": "Давр", "current": selected_range,
         "options": RANGE_OPTIONS},
        {"param": "gran", "label": "Қадам", "current": selected_gran,
         "options": GRAN_OPTIONS},
        {"param": "display", "label": "Кўрсатиш", "current": selected_display,
         "options": DISPLAY_OPTIONS},
    ]

ui.render_header(
    year_options=YEAR_OPTIONS,
    quarter_options=QUARTER_OPTIONS,
    current_year=selected_year,
    current_quarter=selected_quarter,
    current_region=selected_region,
    subtitle=page_subtitle,
    historical_chips=historical_chips,
)


# ---------- Compute cutoff + filter data ----------

target_cutoff = pd.Timestamp(year=selected_year, month=QUARTER_END_MONTH[selected_quarter], day=1)
cutoff_month = min(target_cutoff, DATA_MAX_MONTH)

block_hist = block_hist_full[block_hist_full["month"] <= cutoff_month]
signals = signals_full[signals_full["month"] <= cutoff_month]

scorecard = latest_block_table(block_hist)
comp_hist = composite_history(block_hist)
nat_avg = national_block_average(block_hist)
alerts = evaluate_alerts(signals)


# ---------- View renderers (content only; no header) ----------

def render_national_view() -> None:
    ui.render_kpi_strip(scorecard, comp_hist, alerts)
    ui.render_block_tabs(selected_block)

    map_col, radar_col = st.columns([3, 2], gap="large")
    with map_col, st.container(border=True):
        ui.render_scorecard_map(scorecard, selected_block=selected_block, alerts=alerts)
    with radar_col, st.container(border=True):
        # First option = national average across all 14 regions; rest = per-region profiles.
        radar_options: list[tuple[str | None, str]] = [(None, "Миллий ўртача · 14 вилоят")]
        radar_options += [(r["code"], r["name"]) for r in REGIONS]
        option_codes: list[str | None] = [opt[0] for opt in radar_options]
        default_idx = 0  # default = national average across all 14 regions
        focus = st.selectbox(
            "Радар учун вилоятни танланг:",
            options=option_codes,
            format_func=lambda c: dict(radar_options)[c],
            index=default_idx,
            key="radar_region",
            help="Битта вилоят профилини кўрасиз. 'Миллий ўртача' танланг — 14 та вилоятнинг "
                 "блок-блок ўртама баллари радари.",
        )
        if focus is None:
            focus_label = "Миллий ўртача · 14 вилоят"
            focus_score = float(scorecard["composite"].mean())
        else:
            focus_label = next(r["name"] for r in REGIONS if r["code"] == focus)
            focus_score = float(scorecard.loc[scorecard["region_code"] == focus, "composite"].iloc[0])
        st.markdown(
            ui.card_head(
                f"{focus_label} — 7 блок профили",
                badge=f"{focus_score:.0f} балл",
                caption="Жорий чорак (тўлиқ чизиқ) олдинги чоракка (пунктир) солиштирилган. "
                        "Кенгаймаган ҳудудлар — заиф блоклар.",
            ),
            unsafe_allow_html=True,
        )
        st.plotly_chart(charts.radar_chart(block_hist, focus), width="stretch",
                        config={"displayModeBar": False})

    table_col, alerts_col = st.columns([2, 1], gap="large")
    with table_col, st.container(border=True):
        ui.render_ranked_table(scorecard, comp_hist, selected_block=selected_block)
        # CSV export of the scorecard. Column headers in Uzbek (matching the UI),
        # values rounded to 1 decimal, ranked. UTF-8-sig adds a BOM so Excel
        # opens Cyrillic correctly without manual import settings.
        csv_export = pd.DataFrame({
            "Ўрин": range(1, len(scorecard) + 1),
            "Вилоят": scorecard["region_name"].values,
            "Қисқа номи": scorecard["region_short"].values,
            "МИСП балл": scorecard["composite"].round(1).values,
            "Тоифа": scorecard["tier_label"].values,
            "I. Иқтисодий фаоллик": scorecard["I"].round(1).values,
            "II. Меҳнат бозори": scorecard["II"].round(1).values,
            "III. Тадбиркорлик": scorecard["III"].round(1).values,
            "IV. Инсоний капитал": scorecard["IV"].round(1).values,
            "V. Инфратузилма": scorecard["V"].round(1).values,
            "VI. Молиявий инклюзия": scorecard["VI"].round(1).values,
            "VII. Экологик барқарорлик": scorecard["VII"].round(1).values,
        })
        csv_payload = csv_export.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📊 CSV юклаб олиш",
            data=csv_payload,
            file_name=f"misp_scorecard_{selected_year}_Q{selected_quarter}.csv",
            mime="text/csv",
            key="csv_scorecard",
            help="14 вилоятнинг охирги ой композит + 7 блок баллари. "
                 "Excel учун UTF-8 BOM билан.",
        )
    with alerts_col, st.container(border=True):
        ui.render_alerts_panel(alerts)

    trend_col, bar_col = st.columns([1, 1], gap="large")
    with trend_col, st.container(border=True):
        st.markdown(
            ui.card_head(
                "МИСП тренди: юқори-3 ва паст-3 вилоят",
                badge="12 ой",
                caption="Тўлиқ чизиқлар — рейтинг бошидаги учта вилоят; пунктир — паст рейтингдаги учта вилоят.",
            ),
            unsafe_allow_html=True,
        )
        st.plotly_chart(charts.trend_chart(comp_hist), width="stretch",
                        config={"displayModeBar": False})
    with bar_col, st.container(border=True):
        st.markdown(
            ui.card_head(
                "Блоклар бўйича миллий ўртача",
                badge="охирги ой",
                caption="Ҳар бир блок учун 14 вилоятнинг ўртача балли. Узун чизиқ — миллий даражада яхши натижа.",
            ),
            unsafe_allow_html=True,
        )
        st.plotly_chart(charts.block_bar_chart(nat_avg), width="stretch",
                        config={"displayModeBar": False})

    with st.container(border=True):
        ui.render_comparison_panel(scorecard, default_a="SA", default_b="AN")


def render_region_view(region_code: str) -> None:
    region = next(r for r in REGIONS if r["code"] == region_code)
    n_districts = int((districts["region_code"] == region_code).sum())

    ui.render_region_hero(region_code, scorecard, n_districts)
    ui.render_region_kpi_strip(region_code, scorecard, comp_hist, alerts, nat_avg)

    # PDF region passport — placed near the top so the action button is visible
    # without scrolling. Cached per (region, year, quarter) so re-clicks are free.
    @st.cache_data(show_spinner=False)
    def _passport_bytes(rcode: str, year: int, quarter: str) -> bytes:
        recs_for_pdf = recs_module.top_recommendations(scorecard, nat_avg, rcode, n=3)
        return passport.build_passport(
            rcode, scorecard, alerts, nat_avg, recs_for_pdf,
            period_label=f"{year} йил {quarter} чорак",
        )

    with st.spinner("PDF тайёрланмоқда..."):
        pdf_data = _passport_bytes(region_code, selected_year, selected_quarter)
    pdf_col, _spacer = st.columns([2, 5])
    with pdf_col:
        st.download_button(
            label="📄 PDF паспорт юклаб олиш",
            data=pdf_data,
            file_name=f"misp_passport_{region_code}_{selected_year}_Q{selected_quarter}.pdf",
            mime="application/pdf",
            key=f"pdf_passport_{region_code}",
            help=f"{region['name']} вилоятининг МИСП паспорти "
                 "(балл, 7 блок, огоҳлантиришлар, тавсиялар).",
            use_container_width=True,
        )

    grid_col, radar_col = st.columns([3, 2], gap="large")
    with grid_col, st.container(border=True):
        ui.render_district_grid(region_code, districts)
    with radar_col, st.container(border=True):
        sel_score = float(scorecard.loc[scorecard["region_code"] == region_code, "composite"].iloc[0])
        st.markdown(
            ui.card_head(
                f"7 блок профили — {region['short']}",
                badge=f"{sel_score:.0f} балл",
                caption="Жорий чорак (тўлиқ) олдинги чоракка (пунктир) нисбатан. Заиф блокларга эътибор беринг.",
            ),
            unsafe_allow_html=True,
        )
        st.plotly_chart(charts.radar_chart(block_hist, region_code), width="stretch",
                        config={"displayModeBar": False})

    trend_col, bar_col = st.columns([1, 1], gap="large")
    with trend_col, st.container(border=True):
        st.markdown(
            ui.card_head(
                f"МИСП тренди — {region['short']} vs миллий ўртама",
                badge="12 ой · аномалия маркери",
                caption="Тўлиқ чизиқ — танланган вилоят; пунктир — миллий ўртама; "
                        "қизил доира — статистик аномалия (z-score > 1.5σ).",
            ),
            unsafe_allow_html=True,
        )
        st.plotly_chart(charts.region_trend_chart(comp_hist, region_code), width="stretch",
                        config={"displayModeBar": False})
        ui.render_anomaly_callout(comp_hist, region_code)
    with bar_col, st.container(border=True):
        st.markdown(
            ui.card_head(
                f"Блоклар: {region['short']} vs миллий ўртама",
                badge="охирги ой",
                caption="Тўқ чизиқ — вилоят балли; кулранг — миллий ўртама. Тафовут — устунлик ёки заифлик.",
            ),
            unsafe_allow_html=True,
        )
        st.plotly_chart(charts.region_block_bar_chart(scorecard, nat_avg, region_code),
                        width="stretch", config={"displayModeBar": False})

    barriers, opportunities = similarity.barriers_and_opportunities(
        scorecard, nat_avg, alerts, region_code,
    )
    sim_col, bar_col, opp_col = st.columns([1, 1, 1], gap="large")
    with sim_col, st.container(border=True):
        ui.render_similar_regions(scorecard, region_code, k=5)
    with bar_col, st.container(border=True):
        ui.render_barriers(barriers)
    with opp_col, st.container(border=True):
        ui.render_opportunities(opportunities)

    with st.container(border=True):
        ui.render_alerts_panel(alerts, region_short=region["short"])

    with st.container(border=True):
        ui.render_recommendations(scorecard, nat_avg, region_code, n=3)


def render_district_view(region_code: str, district_idx: int) -> None:
    n_mahallas = int(
        ((mahallas["region_code"] == region_code) & (mahallas["district_idx"] == district_idx)).sum()
    )
    ui.render_district_hero(region_code, district_idx, districts, n_mahallas)
    ui.render_district_kpi_strip(region_code, district_idx, districts, mahallas, scorecard)
    with st.container(border=True):
        ui.render_mahalla_grid(region_code, district_idx, mahallas)


# ---------- Routing ----------

def render_historical_view() -> None:
    """View 4 — Historical Analysis: HP filter, forecast, anomalies, statistics.

    Uses the *unfiltered* `signals_full` so the historical view always shows the
    full multi-year horizon, regardless of the period filter set in the header.
    The period filter is meant for Executive Summary / region snapshots, not
    for time-series analysis where the whole history is the point.
    """
    indicator_meta = next(i for i in ui.HISTORICAL_INDICATORS if i[0] == selected_indicator)
    _, ind_label, ind_unit = indicator_meta

    # Scope: selected region or national average — built from unfiltered signals.
    if selected_region is None:
        sub = signals_full[signals_full["indicator_id"] == selected_indicator]
        series_df = (
            sub.groupby("month", as_index=False)["value"].mean().sort_values("month")
        )
        scope_label = "Миллий ўртача"
    else:
        scope_label = next(r["name"] for r in REGIONS if r["code"] == selected_region)
        sub = signals_full[
            (signals_full["region_code"] == selected_region)
            & (signals_full["indicator_id"] == selected_indicator)
        ]
        series_df = sub.sort_values("month")

    # Period range filter — keep only the last N years of data.
    if selected_range != "all":
        years_back = int(selected_range.rstrip("y"))
        if not series_df.empty:
            data_max = pd.to_datetime(series_df["month"]).max()
            range_cutoff = data_max - pd.DateOffset(years=years_back)
            series_df = series_df[pd.to_datetime(series_df["month"]) >= range_cutoff]

    # Granularity resampling — month → quarter or year (mean aggregation for
    # rate-style indicators; treats time series as average rather than sum).
    if selected_gran in ("quarter", "year"):
        freq = "QE" if selected_gran == "quarter" else "YE"
        series_df = series_df.copy()
        series_df["month"] = pd.to_datetime(series_df["month"])
        series_df = (series_df.set_index("month")
                              .resample(freq)["value"].mean()
                              .reset_index())

    months = pd.to_datetime(series_df["month"]).tolist()
    values = series_df["value"].to_numpy()

    if len(values) < 4:
        st.warning(
            f"Танланган давр учун маълумот етарли эмас ({len(values)} нуқта). "
            "Давр ёки қадамни ўзгартиринг."
        )
        return

    trend, cycle = historical.hp_filter(values, lamb=14400.0)
    forecast = historical.linear_forecast(values, periods=6, sigma_band=1.5)
    scen = historical.scenarios(values, periods=6)
    stats = historical.summary_stats(values)
    cycle_info = historical.cycle_phase(cycle)
    anom_records = analysis.anomaly_records(
        pd.Series(months), pd.Series(values), threshold=1.5
    )
    # Split anomalies by direction so the chart can colour high (red) vs
    # low (purple) markers, matching the View 4 mockup legend.
    anom_high_x = [r["month"] for r in anom_records if r["direction"] == "high"]
    anom_high_y = [r["value"] for r in anom_records if r["direction"] == "high"]
    anom_low_x = [r["month"] for r in anom_records if r["direction"] == "low"]
    anom_low_y = [r["value"] for r in anom_records if r["direction"] == "low"]

    def _build_indicator_url(**overrides: str) -> str:
        """Indicator selector hrefs preserve every other URL param."""
        params = {k: v for k, v in st.query_params.to_dict().items()}
        params.update({k: str(v) for k, v in overrides.items() if v is not None})
        return "?" + urllib.parse.urlencode(params) if params else "?"

    ui.render_indicator_selector(selected_indicator, build_url=_build_indicator_url)
    ui.render_indicator_kpi_strip(
        scope_label=scope_label,
        indicator_label=ind_label,
        unit=ind_unit,
        values=values,
        forecast=forecast,
        n_anomalies=len(anom_records),
    )

    with st.container(border=True):
        st.markdown(
            ui.card_head(
                f"{ind_label} · {scope_label}",
                badge=f"{len(months)} ой тарих + 6 ой прогноз",
                caption="Доимий чизиқ — фактик; қалин чизиқ — HP filter тренди (λ=14400); "
                        "пунктир — линеар прогноз ±1.5σ конверти; қизил доира — аномалия (>1.5σ).",
            ),
            unsafe_allow_html=True,
        )
        y_axis = f"{ind_label} ({ind_unit})" if ind_unit else ind_label
        st.plotly_chart(
            charts.historical_chart(
                months, values, trend, forecast["forecast"],
                forecast["lower"], forecast["upper"],
                anom_high_x, anom_high_y, anom_low_x, anom_low_y,
                y_axis, display_mode=selected_display,
            ),
            width="stretch", config={"displayModeBar": False},
        )
        # CSV download of the indicator series. Column headers in Uzbek; values
        # rounded to 2 decimals; UTF-8-sig BOM so Excel renders Cyrillic.
        scope_slug = scope_label.replace(" ", "_").replace("·", "").replace("__", "_")
        csv_df = pd.DataFrame({
            "Ой": [m.strftime("%Y-%m") for m in months],
            "Индикатор": ind_label,
            "Бирлик": ind_unit or "—",
            "Минтақа": scope_label,
            "Қиймат": [round(float(v), 2) for v in values],
            "HP тренди (силлиқлаштирилган)": [round(float(t), 2) for t in trend],
        })
        st.download_button(
            label="📊 CSV юклаб олиш",
            data=csv_df.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"misp_historical_{selected_indicator}_{scope_slug}.csv",
            mime="text/csv",
            key=f"csv_historical_{selected_indicator}_{selected_region or 'nat'}",
            help="Танланган индикатор учун ойлик хом маълумот + HP filter тренди. "
                 "Excel учун UTF-8 BOM билан.",
        )

    anom_col, cycle_col = st.columns([1, 1], gap="large")
    with anom_col, st.container(border=True):
        ui.render_anomalies_table(anom_records, ind_unit)
    with cycle_col, st.container(border=True):
        st.markdown(
            ui.card_head(
                "Иқтисодий цикл (HP filter)",
                badge="λ = 14 400",
                caption="Тренддан четга чиқиш бар диаграммаси: яшил — юқори, қизил — паст.",
            ),
            unsafe_allow_html=True,
        )
        st.plotly_chart(
            charts.cycle_chart(months, cycle), width="stretch",
            config={"displayModeBar": False},
        )
        ui.render_cycle_stats(cycle_info, stats)

    scen_col, stats_col = st.columns([1, 1], gap="large")
    with scen_col, st.container(border=True):
        ui.render_forecast_scenarios(scen, ind_unit)
    with stats_col, st.container(border=True):
        ui.render_stats_table(stats, ind_unit)


def render_mahalla_view(region_code: str, district_idx: int, mahalla_idx: int) -> None:
    """View 4-of-drill-down: a single mahalla's profile (deepest admin level)."""
    ui.render_mahalla_hero(region_code, district_idx, mahalla_idx, districts, mahallas)
    ui.render_mahalla_kpi_strip(
        region_code, district_idx, mahalla_idx, mahallas, districts, scorecard,
    )

    with st.container(border=True):
        district_row = districts[
            (districts["region_code"] == region_code)
            & (districts["district_idx"] == district_idx)
        ].iloc[0]
        sub = mahallas[
            (mahallas["region_code"] == region_code)
            & (mahallas["district_idx"] == district_idx)
        ]
        st.markdown(
            ui.card_head(
                "Қўшни маҳаллалар",
                badge=f"{len(sub)} маҳалла",
                badge_style="background:#EEEDFE;color:#3C3489",
                caption=f"{district_row['district_name']} тумани таркибидаги бошқа маҳаллаларнинг МИСП баллари. "
                        "Реал маълумотлар йиғилгач, ҳар бир маҳалла учун ўз индикаторлари ҳисобланади.",
            ),
            unsafe_allow_html=True,
        )
        # Reuse the mahalla-grid renderer; exclude the active mahalla so it's
        # not rendered as a link to itself.
        ui.render_mahalla_grid(region_code, district_idx, mahallas, exclude_idx=mahalla_idx)


if selected_view == "historical":
    render_historical_view()
elif selected_region is None:
    render_national_view()
elif selected_district_idx is None:
    render_region_view(selected_region)
elif selected_mahalla_idx is None:
    render_district_view(selected_region, selected_district_idx)
else:
    render_mahalla_view(selected_region, selected_district_idx, selected_mahalla_idx)

ui.render_footer(cutoff_iso=cutoff_month.strftime("%Y-%m"))
