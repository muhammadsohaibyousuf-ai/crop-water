"""Compatibility entry point: python crop_water.py weather.csv [options]."""

from cropwater import DayResult, WeatherDay, read_weather, simulate, write_results
from cropwater.cli import main

__all__ = ["DayResult", "WeatherDay", "read_weather", "simulate", "write_results"]
if __name__ == "__main__":
    raise SystemExit(main())
