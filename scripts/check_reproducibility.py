"""Rebuild archived case study and compare the committed numerical results."""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cropwater.prepare import prepare  # noqa: E402
from cropwater.report import build_report  # noqa: E402


def normalized(value):
    if isinstance(value, float):
        return round(value, 9)
    if isinstance(value, dict):
        return {key: normalized(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalized(item) for item in value]
    return value


def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        weather = Path(tmp) / "lahore_wheat_2023_2024.csv"
        prepare(root / "data/raw/lahore_power_2023_2024.json", weather)
        if weather.read_bytes() != (root / "data/lahore_wheat_2023_2024.csv").read_bytes():
            raise SystemExit("Derived weather differs from committed snapshot")
        actual = build_report(weather, Path(tmp) / "results")
        expected = json.loads((root / "results/summary.json").read_text())
        if normalized(actual) != normalized(expected):
            raise SystemExit("Regenerated summary differs from committed results")
    print("Archived input and numerical results reproduce successfully.")


if __name__ == "__main__":
    main()
