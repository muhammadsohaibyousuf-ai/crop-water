"""Daily single-coefficient root-zone balance in mm; see docs/METHODS.md."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Protocol


def finite(value: float, name: str) -> float:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return value


@dataclass(frozen=True)
class WeatherDay:
    date: str
    rain_mm: float
    et0_mm: float
    kc: float
    irrigation_mm: float = 0.0


@dataclass(frozen=True)
class Decision:
    index: int
    day: WeatherDay
    taw_mm: float
    depletion_after_rain_mm: float
    potential_etc_mm: float


class Policy(Protocol):
    def recommend(self, context: Decision) -> float: ...


@dataclass(frozen=True)
class RainfedPolicy:
    def recommend(self, context: Decision) -> float:
        return 0.0


@dataclass(frozen=True)
class PrescribedPolicy:
    def recommend(self, context: Decision) -> float:
        return context.day.irrigation_mm


@dataclass(frozen=True)
class ThresholdPolicy:
    """Refill before ET if projected unstressed depletion exceeds trigger.

    Today's rain and ET0 are treated as known (retrospective information).
    Management trigger and physiological stress threshold are independent.
    """

    trigger_fraction: float = 0.5
    target_fraction: float = 0.0

    def __post_init__(self) -> None:
        if not (
            math.isfinite(self.trigger_fraction)
            and math.isfinite(self.target_fraction)
            and 0 <= self.target_fraction < self.trigger_fraction <= 1
        ):
            raise ValueError("threshold fractions must satisfy 0 <= target < trigger <= 1")

    def recommend(self, context: Decision) -> float:
        if context.depletion_after_rain_mm + context.potential_etc_mm > self.trigger_fraction * context.taw_mm:
            return max(0.0, context.depletion_after_rain_mm - self.target_fraction * context.taw_mm)
        return 0.0


@dataclass(frozen=True)
class IntervalPolicy:
    interval_days: int = 14
    depth_mm: float = 30.0

    def __post_init__(self) -> None:
        if isinstance(self.interval_days, bool) or not isinstance(self.interval_days, int) or self.interval_days <= 0:
            raise ValueError("interval_days must be a positive integer")
        finite(self.depth_mm, "interval depth")

    def recommend(self, context: Decision) -> float:
        return self.depth_mm if context.index % self.interval_days == 0 else 0.0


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
    start_water_mm: float
    runoff_mm: float
    requested_irrigation_mm: float
    unmet_irrigation_mm: float
    et_deficit_mm: float
    balance_error_mm: float


def validate_weather(weather: Iterable[WeatherDay]) -> list[WeatherDay]:
    days = list(weather)
    if not days:
        raise ValueError("weather must contain at least one day")
    previous = None
    for day in days:
        try:
            current = date.fromisoformat(day.date)
        except (ValueError, TypeError) as error:
            raise ValueError(f"invalid ISO date: {day.date!r}; use YYYY-MM-DD") from error
        if day.date != current.isoformat():
            raise ValueError("dates must use YYYY-MM-DD")
        if previous is not None and current != previous + timedelta(days=1):
            raise ValueError("weather dates must be consecutive daily dates in ascending order")
        previous = current
        for name in ("rain_mm", "et0_mm", "kc", "irrigation_mm"):
            finite(getattr(day, name), f"{name} on {day.date}")
        finite(day.et0_mm * day.kc, f"potential ETc on {day.date}")
    return days


def simulate(
    weather: Iterable[WeatherDay],
    *,
    total_available_water_mm: float,
    initial_water_fraction: float = 1.0,
    depletion_fraction: float = 0.5,
    policy: Policy | None = None,
    seasonal_budget_mm: float | None = None,
    max_daily_irrigation_mm: float | None = None,
    runoff_fraction: float = 0.0,
) -> list[DayResult]:
    """Return daily results. Storage is available water above wilting point.

    Rain and net irrigation arrive before ET; excess drains after ET. None
    selects a threshold policy for compatibility with the original API.
    Budgets and caps limit actual applied water, including prescribed input.
    """
    taw = finite(total_available_water_mm, "total available water")
    if taw == 0:
        raise ValueError("total available water must be positive")
    for name, value in (
        ("initial water fraction", initial_water_fraction),
        ("depletion fraction", depletion_fraction),
        ("runoff fraction", runoff_fraction),
    ):
        finite(value, name)
        if value > 1:
            raise ValueError(f"{name} must be between 0 and 1")
    for name, value in (("seasonal budget", seasonal_budget_mm), ("daily irrigation cap", max_daily_irrigation_mm)):
        if value is not None:
            finite(value, name)
    days = validate_weather(weather)
    if policy is None:
        policy = ThresholdPolicy(max(depletion_fraction, 1e-9))
    water = initial_water_fraction * taw
    remaining = math.inf if seasonal_budget_mm is None else seasonal_budget_mm
    cap = math.inf if max_daily_irrigation_mm is None else max_daily_irrigation_mm
    raw = depletion_fraction * taw
    results = []
    for index, day in enumerate(days):
        start = water
        runoff = day.rain_mm * runoff_fraction
        effective_rain = day.rain_mm - runoff
        potential = day.et0_mm * day.kc
        wet_before_irrigation = finite(start + effective_rain, "wet storage")
        depletion_after_rain = max(0.0, taw - wet_before_irrigation)
        requested = finite(
            policy.recommend(Decision(index, day, taw, depletion_after_rain, potential)), "requested irrigation"
        )
        irrigation = min(requested, cap, remaining)
        remaining = max(0.0, remaining - irrigation)
        wet = finite(wet_before_irrigation + irrigation, "wet storage")
        depletion = max(0.0, taw - wet)
        ks = 1.0 if depletion <= raw else max(0.0, (taw - depletion) / (taw - raw))
        actual = min(potential * ks, wet)
        drainage = max(0.0, wet - actual - taw)
        water = min(taw, max(0.0, wet - actual - drainage))
        residual = math.fsum((start, effective_rain, irrigation, -actual, -drainage, -water))
        results.append(
            DayResult(
                day.date,
                day.rain_mm,
                day.et0_mm,
                day.kc,
                potential,
                actual,
                ks,
                drainage,
                irrigation,
                water,
                taw - water,
                start,
                runoff,
                requested,
                requested - irrigation,
                potential - actual,
                residual,
            )
        )
    return results


def summarize(results: Iterable[DayResult]) -> dict[str, float | int | str]:
    rows = list(results)
    if not rows:
        raise ValueError("cannot summarize empty results")
    totals = {
        name: math.fsum(getattr(row, name) for row in rows)
        for name in (
            "rain_mm",
            "runoff_mm",
            "potential_etc_mm",
            "actual_etc_mm",
            "irrigation_mm",
            "drainage_mm",
            "et_deficit_mm",
            "unmet_irrigation_mm",
        )
    }
    potential = totals["potential_etc_mm"]
    initial, final = rows[0].start_water_mm, rows[-1].soil_water_mm
    return dict(
        totals,
        days=len(rows),
        start_date=rows[0].date,
        end_date=rows[-1].date,
        initial_storage_mm=initial,
        final_storage_mm=final,
        storage_adjusted_irrigation_mm=totals["irrigation_mm"] + initial - final,
        et_deficit_fraction=totals["et_deficit_mm"] / potential if potential else 0.0,
        stress_days=sum(row.et_deficit_mm > 1e-9 for row in rows),
        irrigation_events=sum(row.irrigation_mm > 1e-9 for row in rows),
        max_abs_daily_balance_error_mm=max(abs(row.balance_error_mm) for row in rows),
        seasonal_balance_error_mm=math.fsum(
            (
                initial,
                totals["rain_mm"],
                totals["irrigation_mm"],
                -totals["runoff_mm"],
                -totals["actual_etc_mm"],
                -totals["drainage_mm"],
                -final,
            )
        ),
    )
