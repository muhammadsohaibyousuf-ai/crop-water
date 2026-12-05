"""Scientific verification: independent reference cases and conservation."""

import math
import random
import unittest
from datetime import date, timedelta

from cropwater.model import (
    IntervalPolicy,
    PrescribedPolicy,
    RainfedPolicy,
    ThresholdPolicy,
    WeatherDay,
    simulate,
    summarize,
)


def sequence(count, rain=0, et0=5, kc=1):
    return [WeatherDay((date(2024, 1, 1) + timedelta(days=i)).isoformat(), rain, et0, kc) for i in range(count)]


class ModelTests(unittest.TestCase):
    def test_full_bucket_rain_without_et_drains_all_added_rain(self):
        row = simulate(sequence(1, rain=15, et0=0), total_available_water_mm=10, policy=RainfedPolicy())[0]
        self.assertEqual((row.soil_water_mm, row.drainage_mm), (10, 15))

    def test_empty_bucket_fills_and_excess_drains(self):
        row = simulate(
            sequence(1, rain=15, et0=0), total_available_water_mm=10, initial_water_fraction=0, policy=RainfedPolicy()
        )[0]
        self.assertEqual((row.soil_water_mm, row.drainage_mm), (10, 5))

    def test_et_is_deducted_before_excess_drains(self):
        row = simulate(sequence(1, rain=15, et0=2), total_available_water_mm=10, policy=RainfedPolicy())[0]
        self.assertEqual((row.actual_etc_mm, row.drainage_mm, row.soil_water_mm), (2, 13, 10))

    def test_rain_relief_is_applied_before_stress(self):
        row = simulate(
            sequence(1, rain=8, et0=2), total_available_water_mm=10, initial_water_fraction=0, policy=RainfedPolicy()
        )[0]
        self.assertEqual((row.stress_coefficient, row.actual_etc_mm, row.soil_water_mm), (1, 2, 6))

    def test_fao56_example37_published_tomato_depletion(self):
        # FAO-56 Chapter 8 Example 37: 160 mm TAW, p=.4, initial Dr=55.
        # Values are rounded to 0.1 mm in the published table.
        rows = simulate(
            sequence(10, et0=5, kc=1.2),
            total_available_water_mm=160,
            initial_water_fraction=105 / 160,
            depletion_fraction=0.4,
            policy=RainfedPolicy(),
        )
        expected = [61.0, 67.0, 72.8, 78.3, 83.4, 88.2, 92.6, 96.9, 100.8, 104.5]
        for row, depletion in zip(rows, expected):
            self.assertAlmostEqual(row.depletion_mm, depletion, delta=0.1)

    def test_prescribed_irrigation_is_applied_once(self):
        day = WeatherDay("2024-01-01", 0, 2, 1, irrigation_mm=3)
        row = simulate([day], total_available_water_mm=10, initial_water_fraction=0.4, policy=PrescribedPolicy())[0]
        self.assertEqual((row.irrigation_mm, row.soil_water_mm), (3, 5))

    def test_rainfed_ignores_prescribed_irrigation_column(self):
        day = WeatherDay("2024-01-01", 0, 0, 1, irrigation_mm=3)
        row = simulate([day], total_available_water_mm=10, initial_water_fraction=0, policy=RainfedPolicy())[0]
        self.assertEqual(row.irrigation_mm, 0)

    def test_budget_and_daily_limit_apply_to_actual_water(self):
        rows = simulate(
            sequence(5, et0=0),
            total_available_water_mm=10,
            initial_water_fraction=0,
            policy=IntervalPolicy(1, 10),
            seasonal_budget_mm=7,
            max_daily_irrigation_mm=3,
        )
        self.assertEqual([row.irrigation_mm for row in rows], [3, 3, 1, 0, 0])
        self.assertEqual(sum(row.unmet_irrigation_mm for row in rows), 43)

    def test_zero_budget_allows_drought_and_stress(self):
        rows = simulate(sequence(100), total_available_water_mm=20, seasonal_budget_mm=0)
        self.assertEqual(sum(row.irrigation_mm for row in rows), 0)
        self.assertGreater(summarize(rows)["stress_days"], 90)

    def test_threshold_applies_before_et(self):
        row = simulate(
            sequence(1, et0=2), total_available_water_mm=10, initial_water_fraction=0.4, policy=ThresholdPolicy(0.5, 0)
        )[0]
        self.assertEqual((row.irrigation_mm, row.stress_coefficient, row.soil_water_mm), (6, 1, 8))

    def test_physiological_threshold_is_independent_of_policy(self):
        rows = simulate(
            sequence(20, et0=2), total_available_water_mm=10, depletion_fraction=0.2, policy=ThresholdPolicy(0.9, 0.7)
        )
        self.assertGreater(summarize(rows)["stress_days"], 0)

    def test_runoff_is_removed_and_conserved(self):
        row = simulate(
            sequence(1, rain=10, et0=0),
            total_available_water_mm=20,
            initial_water_fraction=0,
            runoff_fraction=0.25,
            policy=RainfedPolicy(),
        )[0]
        self.assertEqual((row.runoff_mm, row.soil_water_mm, row.balance_error_mm), (2.5, 7.5, 0))

    def test_storage_bounds_and_conservation_across_random_seasons(self):
        rng = random.Random(2026)
        weather = [
            WeatherDay(
                (date(2024, 1, 1) + timedelta(days=i)).isoformat(),
                rng.uniform(0, 100) if rng.random() < 0.18 else 0,
                rng.uniform(0, 12),
                rng.uniform(0.1, 1.4),
            )
            for i in range(400)
        ]
        for policy in (RainfedPolicy(), IntervalPolicy(9, 25), ThresholdPolicy(0.65, 0.2)):
            rows = simulate(
                weather,
                total_available_water_mm=120,
                initial_water_fraction=0.7,
                policy=policy,
                seasonal_budget_mm=300,
                max_daily_irrigation_mm=25,
                runoff_fraction=0.1,
            )
            for row in rows:
                self.assertTrue(0 <= row.soil_water_mm <= 120)
                self.assertTrue(0 <= row.stress_coefficient <= 1)
                self.assertTrue(0 <= row.actual_etc_mm <= row.potential_etc_mm)
                self.assertAlmostEqual(row.soil_water_mm + row.depletion_mm, 120)
                self.assertLess(abs(row.balance_error_mm), 1e-10)
            summary = summarize(rows)
            self.assertLessEqual(summary["irrigation_mm"], 300 + 1e-10)
            self.assertLess(abs(summary["seasonal_balance_error_mm"]), 1e-9)

    def test_et_cannot_exceed_available_water(self):
        row = simulate(sequence(1, et0=100), total_available_water_mm=10, policy=RainfedPolicy())[0]
        self.assertEqual((row.actual_etc_mm, row.et_deficit_mm, row.soil_water_mm), (10, 90, 0))

    def test_endpoint_depletion_fractions_are_defined(self):
        for p in (0, 1):
            rows = simulate(sequence(10), total_available_water_mm=10, depletion_fraction=p, policy=RainfedPolicy())
            self.assertTrue(all(math.isfinite(row.stress_coefficient) for row in rows))

    def test_invalid_parameters(self):
        for kwargs in (
            {"total_available_water_mm": 0},
            {"total_available_water_mm": float("inf")},
            {"initial_water_fraction": -0.1},
            {"initial_water_fraction": 1.1},
            {"depletion_fraction": float("nan")},
            {"runoff_fraction": 1.1},
            {"seasonal_budget_mm": -1},
            {"max_daily_irrigation_mm": float("inf")},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                simulate(sequence(1), **({"total_available_water_mm": 10} | kwargs))

    def test_invalid_weather(self):
        for days in (
            [],
            [WeatherDay("bad", 0, 1, 1)],
            [WeatherDay("20240101", 0, 1, 1)],
            [WeatherDay("2024-01-01", -1, 1, 1)],
            [WeatherDay("2024-01-01", 0, float("nan"), 1)],
            [WeatherDay("2024-01-01", 0, 1e308, 1e308)],
            [WeatherDay("2024-01-01", 0, 1, 1), WeatherDay("2024-01-03", 0, 1, 1)],
            [WeatherDay("2024-01-01", 0, 1, 1), WeatherDay("2024-01-01", 0, 1, 1)],
        ):
            with self.subTest(days=days), self.assertRaises(ValueError):
                simulate(days, total_available_water_mm=10)

    def test_invalid_policy_settings(self):
        for constructor in (
            lambda: ThresholdPolicy(0.3, 0.5),
            lambda: ThresholdPolicy(float("nan")),
            lambda: IntervalPolicy(0),
            lambda: IntervalPolicy(1.5),
            lambda: IntervalPolicy(2, -1),
        ):
            with self.assertRaises(ValueError):
                constructor()

    def test_storage_adjusted_comparison_accounts_for_final_storage(self):
        s = summarize(simulate(sequence(1, et0=5), total_available_water_mm=10, policy=RainfedPolicy()))
        self.assertEqual(s["storage_adjusted_irrigation_mm"], 5)


if __name__ == "__main__":
    unittest.main()
