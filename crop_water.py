"""A small daily root-zone water-balance model."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, TextIO


@dataclass(frozen=True)
class WeatherDay:
    date: str
    rain_mm: float
    et0_mm: float
    kc: float


@dataclass(frozen=True)
class DayResult:
    date: str
    rain_mm: float
    et0_mm: float
    kc: float
    potential_etc_mm: float
    actual_etc_mm: float
    stress_coefficient: float
    drainage_mm: float
    irrigation_mm: float
    soil_water_mm: float
    depletion_mm: float


def simulate(
    weather: Iterable[WeatherDay],
    *,
    total_available_water_mm: float,
    initial_water_fraction: float = 1.0,
    depletion_fraction: float = 0.5,
) -> list[DayResult]:
    """Simulate a soil bucket and recommend refilling when RAW is exceeded."""
    if not math.isfinite(total_available_water_mm) or total_available_water_mm <= 0:
        raise ValueError("total available water must be a finite positive number")
    if not math.isfinite(initial_water_fraction) or not 0 <= initial_water_fraction <= 1:
        raise ValueError("initial water fraction must be between 0 and 1")
    if not math.isfinite(depletion_fraction) or not 0 <= depletion_fraction <= 1:
        raise ValueError("depletion fraction must be between 0 and 1")

    taw = total_available_water_mm
    raw = depletion_fraction * taw
    soil_water = initial_water_fraction * taw
    results = []

    for day in weather:
        values = (day.rain_mm, day.et0_mm, day.kc)
        if not day.date.strip():
            raise ValueError("weather date cannot be empty")
        if any(not math.isfinite(value) or value < 0 for value in values):
            raise ValueError(f"weather values must be finite and non-negative for {day.date}")

        potential_etc = day.et0_mm * day.kc
        water_after_rain = soil_water + day.rain_mm
        drainage = max(0.0, water_after_rain - taw)
        soil_water = min(taw, water_after_rain)
        depletion = taw - soil_water

        if depletion <= raw or raw == taw:
            stress_coefficient = 1.0
        else:
            stress_coefficient = max(0.0, (taw - depletion) / (taw - raw))

        actual_etc = min(potential_etc * stress_coefficient, soil_water)
        soil_water -= actual_etc
        depletion = taw - soil_water

        irrigation = 0.0
        if depletion > raw:
            irrigation = depletion
            soil_water = taw
            depletion = 0.0

        results.append(
            DayResult(
                date=day.date,
                rain_mm=day.rain_mm,
                et0_mm=day.et0_mm,
                kc=day.kc,
                potential_etc_mm=potential_etc,
                actual_etc_mm=actual_etc,
                stress_coefficient=stress_coefficient,
                drainage_mm=drainage,
                irrigation_mm=irrigation,
                soil_water_mm=soil_water,
                depletion_mm=depletion,
            )
        )

    return results


def read_weather(source: TextIO) -> list[WeatherDay]:
    reader = csv.DictReader(source)
    required = {"date", "rain_mm", "et0_mm", "kc"}
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        raise ValueError("input CSV must include date,rain_mm,et0_mm,kc columns")

    weather = []
    for line_number, row in enumerate(reader, start=2):
        try:
            weather.append(
                WeatherDay(
                    date=(row["date"] or "").strip(),
                    rain_mm=float(row["rain_mm"]),
                    et0_mm=float(row["et0_mm"]),
                    kc=float(row["kc"]),
                )
            )
        except (TypeError, ValueError) as error:
            raise ValueError(f"invalid weather data on CSV line {line_number}: {error}") from error
    return weather


def write_results(results: Iterable[DayResult], destination: TextIO) -> None:
    fields = (
        "date",
        "rain_mm",
        "et0_mm",
        "kc",
        "potential_etc_mm",
        "actual_etc_mm",
        "stress_coefficient",
        "drainage_mm",
        "irrigation_mm",
        "soil_water_mm",
        "depletion_mm",
    )
    writer = csv.DictWriter(destination, fieldnames=fields)
    writer.writeheader()
    for result in results:
        writer.writerow({field: getattr(result, field) for field in fields})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", type=Path, help="weather CSV with date,rain_mm,et0_mm,kc")
    parser.add_argument("-o", "--output", type=Path, help="write daily results to this CSV file")
    parser.add_argument("--taw", type=float, default=120.0, help="root-zone available water (mm)")
    parser.add_argument(
        "--initial-water-fraction",
        type=float,
        default=1.0,
        help="initial soil water as a fraction of TAW (default: 1.0)",
    )
    parser.add_argument(
        "--depletion-fraction",
        type=float,
        default=0.5,
        help="fraction of TAW that may be depleted before irrigation (default: 0.5)",
    )
    args = parser.parse_args()

    try:
        with args.input_csv.open(newline="", encoding="utf-8") as source:
            weather = read_weather(source)
        results = simulate(
            weather,
            total_available_water_mm=args.taw,
            initial_water_fraction=args.initial_water_fraction,
            depletion_fraction=args.depletion_fraction,
        )
        if args.output:
            with args.output.open("w", newline="", encoding="utf-8") as destination:
                write_results(results, destination)
        else:
            write_results(results, sys.stdout)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    total_irrigation = sum(result.irrigation_mm for result in results)
    total_drainage = sum(result.drainage_mm for result in results)
    total_actual_etc = sum(result.actual_etc_mm for result in results)
    print(
        f"Days: {len(results)} | Actual ETc: {total_actual_etc:.1f} mm | "
        f"Irrigation: {total_irrigation:.1f} mm | Drainage: {total_drainage:.1f} mm",
        file=sys.stderr if args.output else sys.stdout,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
