# МИСП — Минтақавий иқтисодий соғлиқ панели (прототип)

Streamlit prototype of a regional economic-health dashboard for Uzbekistan,
built from the brief, methodology presentation and four HTML mockups in
[`misp-dashboard/`](misp-dashboard/).

## Run

```bash
./venv/bin/streamlit run app.py
```

Then open <http://localhost:8501>.

## Feature summary

| Mockup view | Status | Where |
|---|---|---|
| **View 1 — Executive Summary** (must-have) | ✅ Complete | National view: KPI strip, scorecard heatmap, ranked region table with sparklines + 7-block columns + tier pills, alerts panel, top-3/bottom-3 trend, national block bars, region comparison panel, **CSV scorecard download** |
| **View 2 — Regional Maps + per-block** | ✅ Complete | Interactive block tab bar above the scorecard (Ялпи МИСП + 7 blocks); picking a tab re-scopes the heatmap colours and highlights the ranked-table column. Region drill-down via cell click. Two-region comparison panel at the bottom. (CSS-grid scorecard retained — same approach the mockup uses; GeoJSON choropleth would be a swap.) |
| **View 3 — Region Profile** | ✅ Complete | Region detail: hero, region KPI strip, district grid, region radar with **3 series** (current quarter, previous quarter, national-average overlay), region trend vs national with anomaly markers, region block bar, similar regions (k-NN), barriers + opportunities, region alerts, auto-recs, **PDF region passport** download |
| **View 4 — Historical Analysis** | ✅ Complete | `/?view=historical`: indicator selector, KPI strip, raw + HP-filter trend + 6-month forecast envelope + anomaly markers, anomaly table, HP cycle bar chart, cycle-stats mini cards, 3-scenario forecast fan, statistics table, **CSV time-series download** |

## Three- (and four-) level drill-down

URL-driven, deep-linkable, browser back/forward works.

| Level | URL | Click target |
|---|---|---|
| 1 — Миллий | `/` | scorecard cell · region name in ranked table · region in similar-regions list |
| 2 — Вилоят | `/?region=SA` | district cell on the region grid |
| 3 — Туман | `/?region=SA&district=5` | mahalla cell on the mahalla grid |
| 4 — Маҳалла | `/?region=SA&district=5&mahalla=3` | sibling mahalla cells (lateral navigation) |

Switching to the historical view: `/?view=historical&indicator=npl_pct[&region=SA]`.

**URL state preservation.** Every internal navigation link goes through a
`_preserve_q(...)` helper that keeps the user's full URL state (period, theme,
relevant region context) intact. Pick year=2023 quarter=II, drill into
Самарқанд, drill into a district, drill back — your period stays at 2023 Q2.
The active block is stripped on drill-down (it's a national-view concept).

Invalid params (bad region code, out-of-range district/mahalla idx, non-numeric)
fall back gracefully to the parent view.

## Project structure

```
app.py                  Streamlit entry — orchestrates 5 view paths + URL routing
misp/
  spec.py               Methodology constants: 7 blocks, 4 tiers, 14 regions, recs templates
  data.py               Synthetic generator (block history + EWS signals + districts + mahallas)
  index.py              Composite calc, scorecard pivot, national averages
  alerts.py             Early-warning rule engine
  recs.py               Auto policy recommendations from weakest blocks
  similarity.py         k-NN similar regions + barriers/opportunities deriver
  analysis.py           Z-score anomaly detection
  historical.py         HP filter, linear forecast, scenarios, summary stats, cycle phase
  passport.py           PDF region passport builder (reportlab + Cyrillic font registration)
  ui.py                 CSS + HTML render helpers (light + dark themes)
  charts.py             Plotly figures (radar, trends, block bars, historical, cycle)
tests/
  test_misp.py          unittest suite — 55 tests
.streamlit/
  config.toml           Theme: navy/teal palette, system sans-serif
misp-dashboard/         Brief: PPTX methodology + 4 HTML mockups + DOCX brief
```

The split follows the natural seam between **methodology / data / analytics**
(spec, data, index, alerts, recs, similarity, analysis, historical) and
**presentation** (ui, charts, passport).

## For whom is this dashboard?

The brief evaluates *понимание задачи* — who would actually use this and
what decisions does it support. Five personas drove the design:

| Persona | Decision they make | Surface they look at |
|---|---|---|
| **Cabinet of Ministers / ЎзАС** | Inter-ministerial response when a region tips into crisis | National KPI strip + active alerts panel + period filter for trend tracking |
| **МДА Иқтисодиёт + Молия** | Inter-budgetary transfer allocation tied to МИСП score | Scorecard map + ranked table + **PDF region passport** |
| **АТБ / World Bank task managers** | Technical-assistance grant targeting | Bottom-3 trend + region detail + barriers + auto-recommendations |
| **Regional governors (хокимы)** | Self-benchmarking; identifying weakest blocks | Region detail + similar regions (k-NN) + opportunities |
| **Civil society / journalists** | Independent oversight; trend reporting | Historical view (HP filter, anomalies, forecast scenarios) — open API surface (planned) |

## Methodology — implemented from the presentation

Source of truth: PPTX slide 8 (weights and tier thresholds) and slide 9
(EWS proxy rules). Anchor block scores per region come from the View 2
mockup, which I verified is internally consistent with the slide-8
weights (Самарқанд: 0.22·61 + 0.18·54 + 0.16·48 + 0.15·72 + 0.12·55 +
0.10·43 + 0.07·66 ≈ 57.1 — matches the mockup pill of 57). The same
relationship is asserted in `tests/test_misp.py` for Самарқанд, Тошкент
ш., and ҚҚР.

### 7 blocks and weights

| # | Block | Weight |
|---|---|---|
| I | Иқтисодий фаоллик | 22% |
| II | Меҳнат бозори | 18% |
| III | Тадбиркорлик ва инвестиция | 16% |
| IV | Инсоний капитал | 15% |
| V | Инфратузилма | 12% |
| VI | Молиявий инклюзия | 10% |
| VII | Экологик барқарорлик | 7% |

### 4 health tiers

| Score | Tier | EWS level |
|---|---|---|
| ≥ 70 | Яхши | 1 — Мониторинг |
| 50–69 | Ўрта | 2 — Диққат |
| 30–49 | Хавф | 3 — Огоҳлантириш |
| < 30 | Тангли | 4 — Кризис |

### Composite formula

For each region, the composite МИСП is the weighted average of the
seven 0–100 block scores: `Σ wᵢ · Bᵢ`. Implemented in
[`misp/index.py`](misp/index.py) as `composite()`. The `tier_of()`
function drives both the colour palette and the alert level.

### Early-warning rules (slide 9)

[`misp/alerts.py`](misp/alerts.py):

| # | Indicator | Trigger | Severity |
|---|---|---|---|
| 1 | Electricity (YoY %) | 3 consecutive negative months | 4 — crisis |
| 2 | Entity reg/liquidation ratio | < 1.0 | 4 — crisis |
| 3 | Migration balance | < −5 000 | 4 — crisis |
| 4 | NPL share (%) | > 10 | 3 — warning |
| 5 | Youth unemployment 15–29 (%) | > 22 | 3 — warning |
| 6 | Budget execution (share of plan) | < 0.85 | 2 — watch |
| 7 | Water intensity (m³ / 1000 USD) | > 600 | 2 — watch |

Synthetic data is seeded so all seven mockup alerts (ҚҚР electricity ·
Сирдарё entities · ҚҚР migration · Хоразм NPL · Сурхондарё youth ·
Қашқадарё budget · Навоий water) fire from the engine, not from
hard-coded constants. Each is asserted by name in the test suite.

### Auto-generated recommendations

[`misp/recs.py`](misp/recs.py): for the region in view, picks the three
blocks with the largest *negative gap to national average*, then emits
one templated recommendation per block from `spec.RECOMMENDATIONS`. The
card includes the region's actual block score, the gap, the responsible
ministry, an indicative budget range, and a target deadline.

### k-NN similar regions

[`misp/similarity.py`](misp/similarity.py): `similar_regions()` runs
Euclidean nearest-neighbour search on each region's 7-block score
vector. Returns top-k closest with rank, composite, and gap. Used by
the View 3 "Ўхшаш вилоятлар" panel — clicking any item navigates to
that region's profile.

### Barriers + opportunities

Same module's `barriers_and_opportunities()` derives:
- **Barriers** — blocks with the largest *negative* gap to national average
  (≤ −2 pts) plus the region's active level-3+ alerts. Capped at 4.
- **Opportunities** — blocks with the largest *positive* gap (≥ +2 pts).
  Capped at 4.

### Anomaly detection

[`misp/analysis.py`](misp/analysis.py): per-region z-score on the
24-month composite series. Points outside ±1.5σ are flagged as
anomalies, overlaid as red circles on the region trend chart, and
listed below it (date + value + z-score + direction).

### Historical analysis (View 4)

[`misp/historical.py`](misp/historical.py):
- **HP filter** (Hodrick-Prescott, λ=14400 for monthly data) — pure
  numpy implementation, no statsmodels dependency. Decomposes a series
  into trend + cycle.
- **Linear-trend forecast** — OLS slope + intercept, ±σ envelope.
- **3-scenario fan** — optimistic (+1σ), base, pessimistic (−1σ) with
  heuristic probability weights (25/55/20).
- **Summary statistics** — μ, σ, OLS slope, lag-1 autocorrelation,
  coefficient of variation.
- **Cycle phase classification** — last cycle value vs amplitude
  threshold → Кенгайиш / Қисқариш / Барқарор.

### PDF region passport

[`misp/passport.py`](misp/passport.py): `build_passport()` produces a
one-page A4 PDF with hero (region name, population), score block
(composite, tier, rank), 7-block scorecard with national gap (sign-
coloured), region-filtered alerts, and 3 policy recommendations.
Auto-registers a Cyrillic-capable TTF (Arial on macOS, DejaVu on Linux);
falls back to Helvetica if neither exists. Served via
`st.download_button` and cached per-region per-period.

## Synthetic data approach

The brief explicitly authorises mock data, and real УзСтат scraping is
flagged as a plus, not a requirement. Two explicit guardrails:

1. **Anchored to the mockup.** Each region × block target score is the
   value shown in View 2 of the mockup. Generated 69-month trajectories
   converge on those anchors at 2025-09 with health-dependent slope,
   mild seasonality and noise.

2. **Signal indicators in natural units.** Seven EWS proxies (electricity
   YoY %, entity ratio, migration balance, NPL %, youth unemployment %,
   budget execution share, water intensity) are generated per region per
   month with health-driven baselines. Per-(region, indicator) latest-month
   overrides make the seven mockup alerts trigger naturally.

District-level scores use the deterministic formula from the View 2
mockup. Mahalla scores cluster around their parent district's score
(±11 pts).

## Data sources

Real data currently in the repo:
- **Region populations** (`pop_mln` in [`misp/spec.py`](misp/spec.py)) come from
  the [ЎзСТАТ Demographic Yearbook 2024](https://stat.uz/en/publications/3640-demographic-yearbook-of-uzbekistan).
- All other indicator series are synthetic, generated by [`misp/data.py`](misp/data.py)
  with deterministic seeds and anchored to the View 2 mockup's per-region target scores.

The full real-vs-synthetic mapping per block × indicator (with source URLs,
frequency, ETL schema, and confidentiality notes) lives in
**[DATA_SOURCES.md](DATA_SOURCES.md)**. The data-layer seam (`misp/data.py`)
is designed so swapping `generate_*` functions for ETL pipelines is a
local change — the rest of the codebase consumes a fixed schema.

## Period filter

Year (2021–2025) and quarter (I–IV) selectors in the navy header drive
a single `cutoff_month`. All downstream tables/charts/alerts/recs use
filtered data (`block_hist[block_hist["month"] <= cutoff_month]`),
so the dashboard re-scopes to any historical snapshot.

The historical view (View 4) also respects the cutoff — its time series
truncates at the selected period.

## Dark mode

URL-driven via `?theme=dark`. Toggle chip in the navy header swaps it.
All internal navigation links (drill-down, back, year/quarter switch,
similar regions list) preserve the theme through `_theme_q*` helpers
in `ui.py`.

Light-mode CSS provides the base look; `DARK_CSS` overrides surface
colours (page bg, card bg, text, borders), ranked-table cells,
recommendations, comparison panel, anomaly callout, scenario rows, and
Streamlit native widget chrome (selectbox, multiselect tags, popovers).

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│  Sources                                                         │
│  • ЎзСТАТ API/Excel  • Марказий банк  • МДА Меҳнат              │
│  • Ўзэнерго SCADA    • МДА Молия       • Солиқ қўмитаси          │
└──────────────────────────────────────────────────────────────────┘
                                ↓  (planned: Airflow + Python ETL)
┌──────────────────────────────────────────────────────────────────┐
│  Storage                                                         │
│  PostgreSQL + TimescaleDB (planned)                              │
│  Currently: in-memory pandas DataFrames from misp/data.py        │
└──────────────────────────────────────────────────────────────────┘
                                ↓
┌──────────────────────────────────────────────────────────────────┐
│  Analytics layer (misp/)                                         │
│  index.py        composite + tier classification                 │
│  alerts.py       EWS rule engine                                 │
│  recs.py         auto policy recommendations                     │
│  similarity.py   k-NN region peers + barriers/opportunities      │
│  analysis.py     z-score anomaly detection                       │
│  historical.py   HP filter, forecast, scenarios, statistics      │
└──────────────────────────────────────────────────────────────────┘
                                ↓
┌──────────────────────────────────────────────────────────────────┐
│  Presentation                                                    │
│  Streamlit + Plotly + custom CSS (misp/ui.py + misp/charts.py)   │
│  PDF region passport via reportlab (misp/passport.py)            │
│  URL state drives drill-down + view switching (deep-linkable)    │
└──────────────────────────────────────────────────────────────────┘
```

## Tests

```bash
./venv/bin/python -m unittest tests.test_misp -v
```

55 tests across nine classes:

- **TestMethodology** — block weights sum to 1.00, tier boundaries, composite formula matches mockup for Самарқанд / Тошкент ш. / ҚҚР, sanity (7 blocks, 14 regions, 4 tiers).
- **TestDataGenerator** — DataFrame shapes (14 regions × 7 blocks × 69 months = 9 786 block-history rows), score ranges, deterministic generation, anchor distance, mahalla shape.
- **TestCutoffFiltering** — cutoff slicing yields expected month counts; ≥12 months available at any selectable year/quarter.
- **TestScorecardPivot** — pivot has expected columns, sorted descending.
- **TestAlertEngine** — all seven mockup alerts fire with the documented severity.
- **TestRecommendations** — N items returned, expected fields, sorted by gap, crisis region has negative gaps.
- **TestAnomalyDetection** — empty/constant series, single outlier, threshold respected.
- **TestHistoricalAnalysis** — HP filter identity, short-series guard, forecast envelope, scenario ordering and probability sum, summary stats fields, cycle phase classification.
- **TestSimilarRegions** — k items, target excluded, sorted by distance, unknown region returns empty.
- **TestBarriersOpportunities** — crisis region has barriers, top region has opportunities, capped at 4.
- **TestPassport** — valid PDF magic bytes, works for crisis region, works with empty recommendations.

## Design choices that depart from the mockup

- **Scorecard map is CSS Grid, not GeoJSON choropleth.** The mockup uses
  the same approach. CSS Grid is faster to ship and the cells are fully
  clickable for drill-down. A real Plotly choropleth with Uzbekistan
  ADM1 boundaries would be the natural upgrade.
- **Block selector is a tab bar (View 2 mockup pattern).** Picking a block
  re-scopes the scorecard heatmap and highlights the ranked-table column;
  other panels (radar, trend, alerts, comparison) stay composite-based on
  purpose — they answer different questions than "which regions are weakest
  on Block VI?" Block param is stripped when leaving the national view.
- **Historical view forecast uses a linear OLS fan, not Prophet/ARIMA.**
  Prophet adds heavy install dependencies; the linear ±σ envelope is
  honest about its simplicity and reads cleanly on the chart.
- **HP filter is implemented from scratch in numpy** (no statsmodels)
  to keep the dependency footprint tight.
- **Sparklines + tier pills are inline HTML, not native Streamlit
  widgets.** Same for scorecard cells, district/mahalla grids, and
  comparison panel. Allows precise visual fidelity to the mockup.
- **Year/quarter chips use HTML `<details>` dropdowns**, not Streamlit
  selectboxes. Streamlit's React layer rejects raw `onchange="..."` on
  `<select>` (React error #231) and its components iframe blocks
  top-level navigation; `<details>` + `<a href>` works through every
  Streamlit version without JS.
- **Historical view ignores the period filter.** The period filter
  truncates Executive Summary / region snapshot data; the historical view
  is *about* showing the multi-year horizon, so it pulls from
  `signals_full` regardless of the active quarter cutoff.
- **Anomaly threshold is 1.5σ, not 2σ.** Prototype data has gentle
  synthetic noise; 2σ would flag zero anomalies.

## What I would do next

1. **Real ЎзСТАТ + Central Bank pulls** for two or three indicators, to
   demonstrate the ETL seam alongside the synthetic generator. Population
   per region is already real ([`misp/spec.py`](misp/spec.py)); GDP and
   industrial production index would be the next two. See
   [`DATA_SOURCES.md`](DATA_SOURCES.md) for the full mapping.
2. **Plotly choropleth** with Uzbekistan ADM1 GeoJSON — replaces the
   CSS-grid scorecard with a real map, supports `on_select="rerun"` for
   click-to-drill.
3. **CSS variable refactor** — move tokens (text, bg, border) to
   `:root[--name]` so the dark theme is just an override block (drops
   ~150 lines of CSS duplication).
4. **API access endpoint** — FastAPI sidecar serving `/api/regions`,
   `/api/alerts`, `/api/passport/{region}.pdf`.
5. **Persistent storage** — PostgreSQL + TimescaleDB schema; Airflow
   ETL skeleton.
6. **Multi-language UI** (Russian, English alongside Uzbek Cyrillic).
7. **Deeper historical models** — Prophet, ARIMA, Bayesian VAR for
   multi-indicator joint forecasting.
