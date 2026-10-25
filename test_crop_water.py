import io
import unittest

from crop_water import DayResult, WeatherDay, read_weather, simulate, write_results


class CropWaterTests(unittest.TestCase):
    def test_rain_fills_bucket_and_excess_drains(self):
        result = simulate(
            [WeatherDay("2026-06-01", 15, 0, 0)],
            total_available_water_mm=10,
        )[0]

        self.assertEqual(result.soil_water_mm, 10)
        self.assertEqual(result.drainage_mm, 5)
        self.assertEqual(result.irrigation_mm, 0)

    def test_recommends_irrigation_after_threshold_is_exceeded(self):
        result = simulate(
            [WeatherDay("2026-06-01", 0, 8, 1)],
            total_available_water_mm=10,
            depletion_fraction=0.5,
        )[0]

        self.assertEqual(result.actual_etc_mm, 8)
        self.assertEqual(result.irrigation_mm, 8)
        self.assertEqual(result.soil_water_mm, 10)
        self.assertEqual(result.depletion_mm, 0)

    def test_stress_reduces_actual_crop_et(self):
        result = simulate(
            [WeatherDay("2026-06-01", 0, 2, 1)],
            total_available_water_mm=10,
            initial_water_fraction=0.4,
            depletion_fraction=0.5,
        )[0]

        self.assertAlmostEqual(result.stress_coefficient, 0.8)
        self.assertAlmostEqual(result.actual_etc_mm, 1.6)
        self.assertAlmostEqual(result.irrigation_mm, 7.6)

    def test_rejects_invalid_weather_values(self):
        with self.assertRaisesRegex(ValueError, "finite and non-negative"):
            simulate(
                [WeatherDay("2026-06-01", -1, 5, 1)],
                total_available_water_mm=100,
            )

    def test_reads_and_writes_csv(self):
        weather = read_weather(io.StringIO("date,rain_mm,et0_mm,kc\n2026-06-01,1,5,0.8\n"))
        results = simulate(weather, total_available_water_mm=100)
        output = io.StringIO()
        write_results(results, output)

        self.assertIn("potential_etc_mm", output.getvalue())
        self.assertIn("2026-06-01", output.getvalue())
        self.assertIsInstance(results[0], DayResult)


if __name__ == "__main__":
    unittest.main()
