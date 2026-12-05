import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from cropwater import read_weather, simulate, write_results
from cropwater.analysis import search_policies, sensitivity
from cropwater.model import RainfedPolicy, WeatherDay
from cropwater.prepare import prepare
from cropwater.report import build_report
from cropwater.weather import extraterrestrial_radiation, hargreaves_et0, wheat_kc

ROOT = Path(__file__).resolve().parents[1]


class WeatherTests(unittest.TestCase):
    def test_fao56_example8_radiation(self):
        self.assertAlmostEqual(extraterrestrial_radiation(-20, 246), 32.2, delta=0.1)

    def test_hargreaves_radiation_units(self):
        # Independent hand calculation with Ra=32.2 MJ/m2/day -> 13.1376 mm/day.
        expected = 0.0023 * (25 + 17.8) * (10**0.5) * (32.2 * 0.408)
        self.assertAlmostEqual(hargreaves_et0(20, 30, -20, date(2023, 9, 3)), expected, delta=0.02)

    def test_polar_radiation_finite(self):
        self.assertGreaterEqual(extraterrestrial_radiation(90, 172), 0)
        self.assertEqual(extraterrestrial_radiation(90, 355), 0)

    def test_invalid_weather_estimators(self):
        for fn in (
            lambda: hargreaves_et0(20, 10, 30, date(2024, 1, 1)),
            lambda: extraterrestrial_radiation(91, 20),
            lambda: extraterrestrial_radiation(30, 0),
            lambda: wheat_kc(165),
        ):
            with self.assertRaises(ValueError):
                fn()

    def test_wheat_curve_bounds_and_stages(self):
        self.assertEqual(wheat_kc(0), 0.3)
        self.assertEqual(wheat_kc(70), 1.15)
        self.assertTrue(all(0.25 <= wheat_kc(i) <= 1.15 for i in range(165)))


class WorkflowTests(unittest.TestCase):
    def test_csv_roundtrip_has_no_summary_row(self):
        weather = read_weather(io.StringIO("date,rain_mm,et0_mm,kc\n2024-01-01,1,5,0.8\n"))
        results = simulate(weather, total_available_water_mm=100, policy=RainfedPolicy())
        output = io.StringIO()
        write_results(results, output)
        rows = list(csv.DictReader(io.StringIO(output.getvalue())))
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(float(rows[0]["actual_etc_mm"]), 4)

    def test_prescribed_column_parsed(self):
        weather = read_weather(io.StringIO("date,rain_mm,et0_mm,kc,irrigation_mm\n2024-01-01,0,5,1,12\n"))
        self.assertEqual(weather[0].irrigation_mm, 12)

    def test_rejects_malformed_csv(self):
        for content in (
            "date,rain_mm\n2024-01-01,0\n",
            "date,rain_mm,et0_mm,kc\n",
            "date,rain_mm,et0_mm,kc\n2024-01-01,x,5,1\n",
            "date,rain_mm,et0_mm,kc\n2024-01-01,0,5,1,EXTRA\n",
            "date,rain_mm,et0_mm,kc,kc\n2024-01-01,0,5,1,1\n",
        ):
            with self.subTest(content=content), self.assertRaises(ValueError):
                read_weather(io.StringIO(content))

    def test_archived_data_preparation_is_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "weather.csv"
            metadata = prepare(ROOT / "data/raw/lahore_power_2023_2024.json", output)
            self.assertEqual(output.read_bytes(), (ROOT / "data/lahore_wheat_2023_2024.csv").read_bytes())
            self.assertEqual(metadata["days"], 165)
            self.assertEqual(
                metadata["raw_sha256"],
                json.loads((ROOT / "data/lahore_wheat_2023_2024.metadata.json").read_text())["raw_sha256"],
            )

    def test_missing_nasa_data_is_not_silently_imputed(self):
        payload = json.loads((ROOT / "data/raw/lahore_power_2023_2024.json").read_text())
        payload["properties"]["parameter"]["T2M_MIN"]["20231115"] = -999
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.json"
            raw.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "missing or invalid"):
                prepare(raw, Path(tmp) / "weather.csv")

    def test_search_selects_minimum_feasible_grid_objective(self):
        with (ROOT / "data/lahore_wheat_2023_2024.csv").open() as source:
            weather = read_weather(source)
        best, candidates = search_policies(weather)
        self.assertIsNotNone(best)
        self.assertEqual(len(candidates), 168)
        self.assertLessEqual(best.summary["et_deficit_fraction"], 0.05 + 1e-12)
        self.assertGreaterEqual(best.summary["final_storage_mm"], 48 - 1e-9)
        self.assertEqual(
            best.summary["storage_adjusted_irrigation_mm"],
            min(c.summary["storage_adjusted_irrigation_mm"] for c in candidates if c.feasible),
        )
        scenarios = sensitivity(weather, best)
        self.assertEqual(len(scenarios), 27)
        self.assertEqual(len({(s["taw_factor"], s["et0_factor"], s["rain_factor"]) for s in scenarios}), 27)

    def test_search_reports_infeasibility(self):
        weather = [WeatherDay("2024-01-01", 0, 1000, 1)]
        best, candidates = search_policies(weather, max_deficit_fraction=0, budgets=(0,))
        self.assertIsNone(best)
        self.assertFalse(any(c.feasible for c in candidates))

    def test_report_artifacts_and_conservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            report = build_report(ROOT / "data/lahore_wheat_2023_2024.csv", output)
            self.assertTrue((output / "report.html").exists())
            for file in output.glob("*.svg"):
                self.assertEqual(ET.parse(file).getroot().tag, "{http://www.w3.org/2000/svg}svg")
            for summary in report["comparison"].values():
                self.assertLess(summary["max_abs_daily_balance_error_mm"], 1e-10)
                self.assertLess(abs(summary["seasonal_balance_error_mm"]), 1e-9)
            # Reproduction must not depend on timestamps or random state.
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            build_report(ROOT / "data/lahore_wheat_2023_2024.csv", output)
            self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})

    def test_cli_stdout_is_valid_csv_and_summary_is_stderr(self):
        result = subprocess.run(
            [sys.executable, "crop_water.py", "example_weather.csv"], cwd=ROOT, text=True, capture_output=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(result.stdout)))), 7)
        self.assertIn("Days: 7", result.stderr)

    def test_cli_preserves_input_on_conflicting_output_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "weather.csv"
            path.write_bytes((ROOT / "example_weather.csv").read_bytes())
            before = path.read_bytes()
            result = subprocess.run(
                [sys.executable, "-m", "cropwater", str(path), "-o", str(path)],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(path.read_bytes(), before)

    def test_cli_reports_bad_input_without_traceback(self):
        result = subprocess.run(
            [sys.executable, "-m", "cropwater", "example_weather.csv", "--taw", "-1"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)

    def test_custom_report_does_not_claim_nasa_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report"
            report = build_report(ROOT / "example_weather.csv", output)
            self.assertIn("User-provided", report["provenance"])

    def test_report_rejects_tampered_weather_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            weather = Path(tmp) / "weather.csv"
            weather.write_bytes((ROOT / "example_weather.csv").read_bytes())
            weather.with_suffix(".metadata.json").write_text(json.dumps({"derived_sha256": "invalid"}))
            with self.assertRaisesRegex(ValueError, "checksum"):
                build_report(weather, Path(tmp) / "report")

    def test_report_preserves_weather_if_output_names_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            weather = Path(tmp) / "rainfed_daily.csv"
            weather.write_bytes((ROOT / "example_weather.csv").read_bytes())
            before = weather.read_bytes()
            with self.assertRaisesRegex(ValueError, "output path"):
                build_report(weather, Path(tmp))
            self.assertEqual(before, weather.read_bytes())

    def test_infeasible_report_removes_stale_optional_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            weather = root / "weather.csv"
            weather.write_text("date,rain_mm,et0_mm,kc\n2024-01-01,0,1000,1\n")
            output = root / "results"
            output.mkdir()
            for name in ("sensitivity.csv", "grid_selected_daily.csv"):
                (output / name).write_text("stale")
            report = build_report(weather, output)
            self.assertIsNone(report["search"]["selected"])
            self.assertFalse((output / "sensitivity.csv").exists())
            self.assertFalse((output / "grid_selected_daily.csv").exists())
            self.assertNotIn('href="sensitivity.csv"', (output / "report.html").read_text())


if __name__ == "__main__":
    unittest.main()
