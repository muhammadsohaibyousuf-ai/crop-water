"""Finite policy search and deterministic scenario sensitivity analysis."""

from dataclasses import dataclass, replace
from itertools import product
from typing import Iterable

from .model import (
    DayResult,
    IntervalPolicy,
    RainfedPolicy,
    ThresholdPolicy,
    WeatherDay,
    finite,
    simulate,
    summarize,
    validate_weather,
)


@dataclass(frozen=True)
class Candidate:
    trigger_fraction: float
    target_fraction: float
    budget_mm: float
    feasible: bool
    summary: dict


def search_policies(
    weather: Iterable[WeatherDay],
    *,
    taw: float = 120,
    depletion_fraction: float = 0.55,
    max_deficit_fraction: float = 0.05,
    minimum_final_fraction: float = 0.4,
    daily_cap_mm: float = 40,
    triggers: tuple = (0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85),
    targets: tuple = (0.0, 0.15, 0.3, 0.45),
    budgets: tuple = (100, 150, 200, 250, 300, 400, 500),
) -> tuple[Candidate | None, list[Candidate]]:
    """Minimize I + S_initial - S_final among feasible finite-grid policies.

    This is an exhaustive search of the stated grid, not a global optimum over
    arbitrary daily schedules. Constraints apply to this historical season.
    """
    days = validate_weather(weather)
    for name, value in (
        ("maximum deficit fraction", max_deficit_fraction),
        ("minimum final fraction", minimum_final_fraction),
    ):
        finite(value, name)
        if value > 1:
            raise ValueError(f"{name} must be between 0 and 1")
    candidates = []
    for trigger, target, budget in product(triggers, targets, budgets):
        if target >= trigger:
            continue
        result = summarize(
            simulate(
                days,
                total_available_water_mm=taw,
                depletion_fraction=depletion_fraction,
                policy=ThresholdPolicy(trigger, target),
                seasonal_budget_mm=budget,
                max_daily_irrigation_mm=daily_cap_mm,
            )
        )
        feasible = (
            result["et_deficit_fraction"] <= max_deficit_fraction + 1e-12
            and result["final_storage_mm"] >= minimum_final_fraction * taw - 1e-9
        )
        candidates.append(Candidate(trigger, target, budget, feasible, result))
    if not candidates:
        raise ValueError("policy grid must contain at least one valid trigger/target/budget combination")
    feasible = [candidate for candidate in candidates if candidate.feasible]
    best = min(
        feasible,
        key=lambda c: (
            c.summary["storage_adjusted_irrigation_mm"],
            c.summary["irrigation_mm"],
            c.summary["et_deficit_fraction"],
            c.trigger_fraction,
            c.target_fraction,
            c.budget_mm,
        ),
        default=None,
    )
    return best, candidates


def sensitivity(
    weather: Iterable[WeatherDay], candidate: Candidate, *, taw: float = 120, depletion_fraction: float = 0.55
) -> list[dict]:
    """27 combinations of TAW, ET0, and rainfall multipliers; fixed chosen policy.

    Scenario ranges are assumptions, not confidence intervals. No re-tuning.
    """
    days = validate_weather(weather)
    rows = []
    for soil_factor, et_factor, rain_factor in product((0.8, 1.0, 1.2), repeat=3):
        scenario = [replace(day, et0_mm=day.et0_mm * et_factor, rain_mm=day.rain_mm * rain_factor) for day in days]
        summary = summarize(
            simulate(
                scenario,
                total_available_water_mm=taw * soil_factor,
                depletion_fraction=depletion_fraction,
                policy=ThresholdPolicy(candidate.trigger_fraction, candidate.target_fraction),
                seasonal_budget_mm=candidate.budget_mm,
                max_daily_irrigation_mm=40,
            )
        )
        rows.append(dict(taw_factor=soil_factor, et0_factor=et_factor, rain_factor=rain_factor, **summary))
    return rows


def compare(weather: Iterable[WeatherDay], best: Candidate | None, *, taw: float = 120) -> dict[str, list[DayResult]]:
    days = validate_weather(weather)
    policies = {
        "Rainfed": (RainfedPolicy(), None),
        "Fixed interval": (IntervalPolicy(14, 30), None),
        "Threshold": (ThresholdPolicy(0.5, 0.0), None),
        "Budget limited": (ThresholdPolicy(0.5, 0.0), 100),
    }
    if best is not None:
        policies["Grid selected"] = (ThresholdPolicy(best.trigger_fraction, best.target_fraction), best.budget_mm)
    return {
        name: simulate(
            days,
            total_available_water_mm=taw,
            depletion_fraction=0.55,
            policy=policy,
            seasonal_budget_mm=budget,
            max_daily_irrigation_mm=40,
        )
        for name, (policy, budget) in policies.items()
    }
