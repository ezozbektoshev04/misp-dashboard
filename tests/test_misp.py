"""Methodology tests for the МИСП prototype.

Run with:  ./venv/bin/python -m unittest tests.test_misp -v

Covers:
  - Block weights sum to 1.0
  - Tier classification at the four boundaries (≥70 / 50–69 / 30–49 / <30)
  - Composite formula matches the View 2 mockup's anchor regions
  - Generator output shapes (block history × region × month × block)
  - Generators are deterministic (same call → same DataFrame)
  - Latest-month block scores stay close to the per-region anchors
  - Alert engine fires the seven mockup alerts (KK electricity, Сирдарё entities,
    KK migration, Хоразм NPL, Сурхондарё youth, Қашқадарё budget, Навоий water)
  - District / mahalla score formulas stay inside their documented ranges
"""
from __future__ import annotations

import unittest

import pandas as pd

from misp.alerts import evaluate_alerts
from misp.data import (
    generate_block_history,
    generate_district_data,
    generate_mahalla_data,
    generate_signal_indicators,
)
from misp.index import composite, latest_block_table
from misp.spec import BLOCKS, DISTRICT_NAMES, MAHALLA_NAMES, REGIONS, TIERS, tier_of


class TestMethodology(unittest.TestCase):
    def test_block_weights_sum_to_one(self):
        total = sum(b["weight"] for b in BLOCKS)
        self.assertAlmostEqual(total, 1.0, places=6,
                               msg="Block weights must sum to 1.00 (slide 8)")

    def test_seven_blocks(self):
        self.assertEqual(len(BLOCKS), 7)
        self.assertEqual([b["id"] for b in BLOCKS],
                         ["I", "II", "III", "IV", "V", "VI", "VII"])

    def test_four_tiers(self):
        self.assertEqual(len(TIERS), 4)

    def test_tier_boundaries(self):
        # Above 70 → Яхши
        self.assertEqual(tier_of(99.9)["label"], "Яхши")
        self.assertEqual(tier_of(70.0)["label"], "Яхши")
        # 50–69.99 → Ўрта
        self.assertEqual(tier_of(69.99)["label"], "Ўрта")
        self.assertEqual(tier_of(50.0)["label"], "Ўрта")
        # 30–49.99 → Хавф
        self.assertEqual(tier_of(49.99)["label"], "Хавф")
        self.assertEqual(tier_of(30.0)["label"], "Хавф")
        # <30 → Тангли
        self.assertEqual(tier_of(29.99)["label"], "Тангли")
        self.assertEqual(tier_of(0.0)["label"], "Тангли")

    def test_composite_matches_mockup_samarkand(self):
        # Mockup s=[57, 61, 54, 48, 72, 55, 43, 66] → composite shown as 57
        scores = {"I": 61, "II": 54, "III": 48, "IV": 72, "V": 55, "VI": 43, "VII": 66}
        self.assertAlmostEqual(composite(scores), 57.14, places=2)

    def test_composite_matches_mockup_tashkent_city(self):
        scores = {"I": 82, "II": 71, "III": 78, "IV": 80, "V": 75, "VI": 68, "VII": 62}
        self.assertAlmostEqual(composite(scores), 75.44, places=2)

    def test_composite_matches_mockup_karakalpakstan(self):
        scores = {"I": 25, "II": 30, "III": 18, "IV": 32, "V": 22, "VI": 25, "VII": 38}
        self.assertAlmostEqual(composite(scores), 26.38, places=2)

    def test_fourteen_regions(self):
        self.assertEqual(len(REGIONS), 14)


class TestDataGenerator(unittest.TestCase):
    EXPECTED_MONTHS = 69  # 2020-01 → 2025-09 (extended for the year/quarter filter)

    def test_block_history_shape(self):
        df = generate_block_history()
        self.assertEqual(df["region_code"].nunique(), 14)
        self.assertEqual(df["block_id"].nunique(), 7)
        self.assertEqual(df["month"].nunique(), self.EXPECTED_MONTHS)
        self.assertEqual(len(df), 14 * 7 * self.EXPECTED_MONTHS)
        self.assertEqual(df["month"].min(), pd.Timestamp("2020-01-01"))
        self.assertEqual(df["month"].max(), pd.Timestamp("2025-09-01"))

    def test_block_history_scores_in_range(self):
        df = generate_block_history()
        self.assertTrue((df["score"] >= 0).all())
        self.assertTrue((df["score"] <= 100).all())

    def test_block_history_anchored_to_targets(self):
        """Latest-month block scores must land within ±5 points of the per-region anchor."""
        df = generate_block_history()
        latest = df[df["month"] == df["month"].max()]
        for region in REGIONS:
            for bidx, anchor in enumerate(region["anchor_blocks"]):
                actual = latest[
                    (latest["region_code"] == region["code"])
                    & (latest["block_id"] == BLOCKS[bidx]["id"])
                ]["score"].iloc[0]
                self.assertLess(
                    abs(actual - anchor), 5,
                    msg=f"{region['code']} {BLOCKS[bidx]['id']}: anchor={anchor}, got={actual:.1f}"
                )

    def test_block_history_is_deterministic(self):
        # Two calls should produce identical DataFrames (seeded RNG).
        a = generate_block_history()
        b = generate_block_history()
        self.assertTrue(a.equals(b))

    def test_signal_indicators_shape(self):
        df = generate_signal_indicators()
        self.assertEqual(df["region_code"].nunique(), 14)
        self.assertEqual(df["indicator_id"].nunique(), 7)
        self.assertEqual(df["month"].nunique(), self.EXPECTED_MONTHS)

    def test_district_data_shape(self):
        df = generate_district_data()
        self.assertEqual(df["region_code"].nunique(), 14)
        self.assertEqual(df["district_idx"].nunique(), len(DISTRICT_NAMES))
        self.assertEqual(len(df), 14 * len(DISTRICT_NAMES))

    def test_district_score_in_documented_range(self):
        # Formula clips to [15, 95]
        df = generate_district_data()
        self.assertTrue((df["composite"] >= 15).all())
        self.assertTrue((df["composite"] <= 95).all())

    def test_mahalla_data_shape(self):
        df = generate_mahalla_data()
        self.assertEqual(df["region_code"].nunique(), 14)
        self.assertEqual(df["district_idx"].nunique(), len(DISTRICT_NAMES))
        self.assertEqual(df["mahalla_idx"].nunique(), len(MAHALLA_NAMES))
        self.assertEqual(len(df), 14 * len(DISTRICT_NAMES) * len(MAHALLA_NAMES))

    def test_mahalla_score_in_documented_range(self):
        df = generate_mahalla_data()
        self.assertTrue((df["composite"] >= 10).all())
        self.assertTrue((df["composite"] <= 98).all())


class TestScorecardPivot(unittest.TestCase):
    def test_latest_block_table_one_row_per_region(self):
        df = latest_block_table(generate_block_history())
        self.assertEqual(len(df), 14)
        # Composite + 7 block columns are present
        for bid in ["I", "II", "III", "IV", "V", "VI", "VII"]:
            self.assertIn(bid, df.columns)
        self.assertIn("composite", df.columns)
        self.assertIn("tier_level", df.columns)

    def test_scorecard_sorted_descending(self):
        df = latest_block_table(generate_block_history())
        composites = df["composite"].tolist()
        self.assertEqual(composites, sorted(composites, reverse=True))


class TestAlertEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signals = generate_signal_indicators()
        cls.alerts = evaluate_alerts(cls.signals)

    def test_seven_mockup_alerts_fire(self):
        # The mockup highlights 7 alerts; our engine should fire at least those.
        self.assertGreaterEqual(len(self.alerts), 7)

    def _expect(self, region: str, indicator: str, severity: int) -> None:
        match = self.alerts[
            (self.alerts["region"] == region) & (self.alerts["indicator"] == indicator)
        ]
        self.assertEqual(len(match), 1,
                         f"expected exactly one alert: {region} · {indicator}")
        self.assertEqual(match.iloc[0]["severity"], severity,
                         f"severity mismatch for {region} · {indicator}")

    def test_kk_electricity_three_month_decline(self):
        self._expect("Қорақалп.", "Электр энергия", 4)

    def test_kk_migration_negative(self):
        self._expect("Қорақалп.", "Миграция", 4)

    def test_sirdaryo_entity_ratio(self):
        self._expect("Сирдарё", "Корхоналар", 4)

    def test_khorezm_npl_above_threshold(self):
        self._expect("Хоразм", "НПЛ", 3)

    def test_surxon_youth_unemployment(self):
        self._expect("Сурхон.", "Ёш ишсизлик", 3)

    def test_qashqadaryo_budget_shortfall(self):
        self._expect("Қашқадарё", "Бюджет", 2)

    def test_navoi_water_intensity(self):
        self._expect("Навоий", "Сув сарфи", 2)


class TestCutoffFiltering(unittest.TestCase):
    """The dashboard filters block_history to month <= cutoff. Verify the slice
    behaves correctly for arbitrary year/quarter cutoffs."""

    QUARTER_END_MONTH = {"I": 3, "II": 6, "III": 9, "IV": 12}

    @classmethod
    def setUpClass(cls):
        from misp.data import generate_block_history
        cls.bh = generate_block_history()

    def _slice(self, year: int, quarter: str):
        cutoff = pd.Timestamp(year=year, month=self.QUARTER_END_MONTH[quarter], day=1)
        return self.bh[self.bh["month"] <= cutoff], cutoff

    def test_cutoff_2025_q3_includes_full_history(self):
        sub, cutoff = self._slice(2025, "III")
        self.assertEqual(sub["month"].max(), cutoff)
        self.assertEqual(len(sub), len(self.bh))

    def test_cutoff_2024_q2_truncates(self):
        sub, _ = self._slice(2024, "II")
        self.assertEqual(sub["month"].max(), pd.Timestamp("2024-06-01"))
        # 14 regions × 7 blocks × 54 months (2020-01 → 2024-06)
        self.assertEqual(len(sub), 14 * 7 * 54)

    def test_cutoff_yields_at_least_12_months_for_any_supported_year(self):
        # The dashboard uses last 12 months for trend charts; ensure that's available.
        for year in (2021, 2022, 2023, 2024, 2025):
            for quarter in ("I", "II", "III", "IV"):
                cutoff = pd.Timestamp(year=year, month=self.QUARTER_END_MONTH[quarter], day=1)
                cutoff = min(cutoff, self.bh["month"].max())
                sub = self.bh[self.bh["month"] <= cutoff]
                months = sub["month"].nunique()
                self.assertGreaterEqual(
                    months, 12,
                    f"only {months} months at cutoff {year}-{quarter}",
                )


class TestRecommendations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from misp.index import latest_block_table, national_block_average
        from misp.data import generate_block_history
        from misp.recs import top_recommendations
        cls.top_recommendations = staticmethod(top_recommendations)
        bh = generate_block_history()
        cls.scorecard = latest_block_table(bh)
        cls.nat_avg = national_block_average(bh)

    def test_returns_n_items(self):
        for n in (1, 3, 5, 7):
            recs = self.top_recommendations(self.scorecard, self.nat_avg, "SA", n=n)
            self.assertEqual(len(recs), n)

    def test_recs_have_expected_fields(self):
        recs = self.top_recommendations(self.scorecard, self.nat_avg, "SA", n=3)
        for r in recs:
            self.assertIn("block_id", r)
            self.assertIn("block", r)
            self.assertIn("region_score", r)
            self.assertIn("national_score", r)
            self.assertIn("gap", r)
            self.assertIn("rec", r)
            for key in ("title", "description", "owner", "budget", "deadline"):
                self.assertIn(key, r["rec"])

    def test_recs_sorted_by_gap_ascending(self):
        # First rec should have the most-negative gap to national.
        recs = self.top_recommendations(self.scorecard, self.nat_avg, "SA", n=7)
        gaps = [r["gap"] for r in recs]
        self.assertEqual(gaps, sorted(gaps))

    def test_crisis_region_has_negative_gaps(self):
        # Karakalpakstan is in crisis tier; its top rec should reflect a negative gap.
        recs = self.top_recommendations(self.scorecard, self.nat_avg, "KK", n=3)
        self.assertLess(recs[0]["gap"], 0)


class TestAnomalyDetection(unittest.TestCase):
    def test_empty_series(self):
        import pandas as pd
        from misp.analysis import detect_anomalies
        result = detect_anomalies(pd.Series([], dtype=float))
        self.assertTrue(result.empty)

    def test_constant_series_no_anomalies(self):
        import pandas as pd
        from misp.analysis import detect_anomalies
        series = pd.Series([50.0] * 12)
        result = detect_anomalies(series)
        self.assertFalse(result.any())

    def test_single_outlier_flagged(self):
        import pandas as pd
        from misp.analysis import detect_anomalies
        # 11 values around 50, one at 150 → strong outlier
        series = pd.Series([50.0] * 11 + [150.0])
        result = detect_anomalies(series, threshold=2.0)
        self.assertTrue(result.iloc[-1])
        self.assertFalse(result.iloc[:-1].any())

    def test_threshold_respected(self):
        import pandas as pd
        from misp.analysis import detect_anomalies
        # Mild deviation: should be flagged at low threshold, not at high
        series = pd.Series([50, 50, 50, 50, 50, 55])
        loose = detect_anomalies(series, threshold=1.0)
        strict = detect_anomalies(series, threshold=3.0)
        self.assertTrue(loose.any())
        self.assertFalse(strict.any())

    def test_anomaly_records_structure(self):
        import pandas as pd
        from misp.analysis import anomaly_records
        months = pd.Series(pd.date_range("2024-01-01", periods=12, freq="MS"))
        values = pd.Series([50.0] * 11 + [100.0])
        records = anomaly_records(months, values, threshold=2.0)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["direction"], "high")
        self.assertGreater(records[0]["z_score"], 2.0)


class TestHistoricalAnalysis(unittest.TestCase):
    def test_hp_filter_decomposes_to_trend_plus_cycle(self):
        import numpy as np
        from misp.historical import hp_filter
        rng = np.random.default_rng(7)
        n = 60
        # underlying linear trend + sinusoidal cycle + noise
        signal = np.linspace(50, 70, n) + 3 * np.sin(np.linspace(0, 4 * np.pi, n)) + rng.normal(0, 0.5, n)
        trend, cycle = hp_filter(signal, lamb=14400)
        self.assertEqual(len(trend), n)
        self.assertEqual(len(cycle), n)
        # Identity: trend + cycle == values
        for i in range(n):
            self.assertAlmostEqual(trend[i] + cycle[i], signal[i], places=6)
        # Trend should be monotone-ish (mean(trend[:30]) < mean(trend[30:]))
        self.assertLess(np.mean(trend[:30]), np.mean(trend[30:]))

    def test_hp_filter_short_series(self):
        import numpy as np
        from misp.historical import hp_filter
        # n < 4 → return identity
        trend, cycle = hp_filter([10.0, 11.0, 12.0])
        self.assertEqual(len(trend), 3)
        self.assertTrue(np.allclose(cycle, 0))

    def test_linear_forecast_envelope(self):
        import numpy as np
        from misp.historical import linear_forecast
        # Linear data → forecast continues line; lower < forecast < upper
        y = np.linspace(0, 10, 50)
        f = linear_forecast(y, periods=6, sigma_band=1.5)
        self.assertEqual(len(f["forecast"]), 6)
        self.assertEqual(len(f["lower"]), 6)
        self.assertEqual(len(f["upper"]), 6)
        self.assertTrue((f["upper"] >= f["forecast"]).all())
        self.assertTrue((f["forecast"] >= f["lower"]).all())
        # Slope should be ~ 10/49
        self.assertAlmostEqual(f["slope"], 10 / 49, places=3)

    def test_scenarios_has_three(self):
        import numpy as np
        from misp.historical import scenarios
        s = scenarios(np.linspace(0, 5, 30), periods=6)
        self.assertIn("optimistic", s)
        self.assertIn("base", s)
        self.assertIn("pessimistic", s)
        self.assertEqual(len(s["base"]), 6)
        # Probabilities sum to 1.0
        total = sum(s["probabilities"].values())
        self.assertAlmostEqual(total, 1.0, places=2)
        # Optimistic > base > pessimistic at the last point
        self.assertGreater(s["optimistic"][-1], s["base"][-1])
        self.assertGreater(s["base"][-1], s["pessimistic"][-1])

    def test_summary_stats_fields(self):
        import numpy as np
        from misp.historical import summary_stats
        y = np.array([10.0, 12.0, 11.0, 13.0, 14.0, 15.0])
        s = summary_stats(y)
        for key in ("mean", "std", "n", "ols_slope", "autocorr_lag1", "cv"):
            self.assertIn(key, s)
        self.assertEqual(s["n"], 6)
        self.assertGreater(s["ols_slope"], 0)  # increasing series

    def test_cycle_phase_classification(self):
        import numpy as np
        from misp.historical import cycle_phase
        # Cycle ending high → expansion
        cycle = np.array([0.0] * 20 + [3.0])
        info = cycle_phase(cycle)
        self.assertEqual(info["phase"], "Кенгайиш")
        # Cycle ending low → contraction
        cycle2 = np.array([0.0] * 20 + [-3.0])
        info2 = cycle_phase(cycle2)
        self.assertEqual(info2["phase"], "Қисқариш")


class TestSimilarRegions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from misp.data import generate_block_history
        from misp.index import latest_block_table
        cls.scorecard = latest_block_table(generate_block_history())

    def test_returns_k_items(self):
        from misp.similarity import similar_regions
        for k in (1, 3, 5, 10):
            out = similar_regions(self.scorecard, "SA", k=k)
            self.assertEqual(len(out), k)

    def test_excludes_target_region(self):
        from misp.similarity import similar_regions
        out = similar_regions(self.scorecard, "SA", k=13)  # all others
        self.assertEqual(len(out), 13)
        codes = {item["region_code"] for item in out}
        self.assertNotIn("SA", codes)

    def test_sorted_by_distance(self):
        from misp.similarity import similar_regions
        out = similar_regions(self.scorecard, "SA", k=13)
        distances = [item["distance"] for item in out]
        self.assertEqual(distances, sorted(distances))

    def test_unknown_region_returns_empty(self):
        from misp.similarity import similar_regions
        self.assertEqual(similar_regions(self.scorecard, "XX", k=5), [])


class TestBarriersOpportunities(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from misp.alerts import evaluate_alerts
        from misp.data import generate_block_history, generate_signal_indicators
        from misp.index import latest_block_table, national_block_average
        bh = generate_block_history()
        cls.scorecard = latest_block_table(bh)
        cls.nat_avg = national_block_average(bh)
        cls.alerts = evaluate_alerts(generate_signal_indicators())

    def test_crisis_region_has_barriers(self):
        from misp.similarity import barriers_and_opportunities
        barriers, _ = barriers_and_opportunities(
            self.scorecard, self.nat_avg, self.alerts, "KK"  # Karakalpakstan, crisis tier
        )
        self.assertGreater(len(barriers), 0)

    def test_top_region_has_opportunities(self):
        from misp.similarity import barriers_and_opportunities
        _, opportunities = barriers_and_opportunities(
            self.scorecard, self.nat_avg, self.alerts, "TS"  # Tashkent city, top tier
        )
        self.assertGreater(len(opportunities), 0)

    def test_caps_at_four(self):
        from misp.similarity import barriers_and_opportunities
        b, o = barriers_and_opportunities(self.scorecard, self.nat_avg, self.alerts, "KK")
        self.assertLessEqual(len(b), 4)
        self.assertLessEqual(len(o), 4)


class TestPassport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from misp.alerts import evaluate_alerts
        from misp.data import generate_block_history, generate_signal_indicators
        from misp.index import latest_block_table, national_block_average
        from misp.recs import top_recommendations
        bh = generate_block_history()
        cls.scorecard = latest_block_table(bh)
        cls.nat_avg = national_block_average(bh)
        cls.alerts = evaluate_alerts(generate_signal_indicators())
        cls.recs = top_recommendations(cls.scorecard, cls.nat_avg, "SA", n=3)

    def test_returns_pdf_bytes(self):
        from misp.passport import build_passport
        pdf = build_passport("SA", self.scorecard, self.alerts, self.nat_avg, self.recs,
                              period_label="2025 йил III чорак")
        self.assertIsInstance(pdf, bytes)
        self.assertGreater(len(pdf), 1000)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_works_for_crisis_region(self):
        from misp.passport import build_passport
        from misp.recs import top_recommendations
        recs = top_recommendations(self.scorecard, self.nat_avg, "KK", n=3)
        pdf = build_passport("KK", self.scorecard, self.alerts, self.nat_avg, recs)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_works_with_no_recs(self):
        from misp.passport import build_passport
        pdf = build_passport("SA", self.scorecard, self.alerts, self.nat_avg, [])
        self.assertTrue(pdf.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
