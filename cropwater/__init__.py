"""Reproducible daily crop-water balance and irrigation experiments."""

from .model import DayResult, WeatherDay, simulate, summarize
from .io import read_weather, write_results

__version__ = "1.0.0"
__all__ = ["DayResult", "WeatherDay", "simulate", "summarize", "read_weather", "write_results"]
