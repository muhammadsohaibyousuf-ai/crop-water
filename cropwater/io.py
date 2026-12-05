"""Strict CSV input and machine-readable output."""

import csv
from dataclasses import asdict, fields
from typing import Iterable, TextIO
from .model import DayResult, WeatherDay, validate_weather


def read_weather(source: TextIO) -> list[WeatherDay]:
    reader = csv.DictReader(source)
    required = {"date", "rain_mm", "et0_mm", "kc"}
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        raise ValueError("input CSV must include date,rain_mm,et0_mm,kc columns")
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("duplicate CSV column names")
    weather = []
    for line_number, row in enumerate(reader, start=2):
        try:
            if None in row:
                raise ValueError("too many CSV fields")
            weather.append(
                WeatherDay(
                    (row["date"] or "").strip(),
                    float(row["rain_mm"]),
                    float(row["et0_mm"]),
                    float(row["kc"]),
                    float(row.get("irrigation_mm", "0")),
                )
            )
        except (ValueError, TypeError) as error:
            raise ValueError(f"invalid weather data on CSV line {line_number}: {error}") from error
    return validate_weather(weather)


def write_results(results: Iterable[DayResult], destination: TextIO) -> None:
    writer = csv.DictWriter(destination, fieldnames=[field.name for field in fields(DayResult)], lineterminator="\n")
    writer.writeheader()
    writer.writerows(asdict(row) for row in results)
