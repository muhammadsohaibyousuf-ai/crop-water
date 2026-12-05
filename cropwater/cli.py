"""Command-line interface; works without third-party dependencies."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .io import read_weather, write_results
from .model import IntervalPolicy, PrescribedPolicy, RainfedPolicy, ThresholdPolicy, simulate, summarize
from .prepare import prepare
from .report import build_report


def main(argv: list[str] | None = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    commands = ("simulate", "demo", "prepare")
    if args_list and args_list[0] not in commands and args_list[0] not in ("-h", "--help"):
        args_list.insert(0, "simulate")  # original python crop_water.py input.csv interface
    parser = argparse.ArgumentParser(description="Daily crop-water balance and reproducible irrigation experiments")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("simulate", help="simulate a daily weather CSV")
    run.add_argument("input_csv", type=Path)
    run.add_argument("-o", "--output", type=Path)
    run.add_argument("--summary-json", type=Path)
    run.add_argument("--taw", type=float, default=120)
    run.add_argument("--initial-water-fraction", type=float, default=1)
    run.add_argument(
        "--depletion-fraction", type=float, default=0.5, help="physiological stress threshold as fraction of TAW"
    )
    run.add_argument("--policy", choices=("threshold", "rainfed", "interval", "prescribed"), default="threshold")
    run.add_argument("--trigger", type=float, default=0.5, help="management trigger, independent of stress threshold")
    run.add_argument("--target", type=float, default=0, help="target depletion fraction after refill")
    run.add_argument("--interval-days", type=int, default=14)
    run.add_argument("--depth", type=float, default=30, help="fixed interval net depth in mm")
    run.add_argument("--budget", type=float, help="seasonal net irrigation cap in mm")
    run.add_argument("--daily-cap", type=float, help="daily net irrigation cap in mm")
    run.add_argument("--runoff-fraction", type=float, default=0)
    demo = sub.add_parser("demo", help="run policy search, sensitivity, and generate offline HTML report")
    demo.add_argument("--weather", type=Path, default=Path("data/lahore_wheat_2023_2024.csv"))
    demo.add_argument("--out", type=Path, default=Path("results"))
    prep = sub.add_parser("prepare", help="rebuild case-study CSV from archived NASA POWER JSON")
    prep.add_argument("--raw", type=Path, default=Path("data/raw/lahore_power_2023_2024.json"))
    prep.add_argument("--output", type=Path, default=Path("data/lahore_wheat_2023_2024.csv"))
    args = parser.parse_args(args_list)
    try:
        if args.command == "prepare":
            print(json.dumps(prepare(args.raw, args.output), indent=2))
        elif args.command == "demo":
            report = build_report(args.weather, args.out)
            print(f"Report: {(args.out / 'report.html').resolve()}")
            print(f"Policies searched: {report['search']['candidates']}; feasible: {report['search']['feasible']}")
        else:
            paths = [args.input_csv] + [p for p in (args.output, args.summary_json) if p is not None]
            if len({p.resolve() for p in paths}) != len(paths):
                raise ValueError("input, daily output, and summary paths must be different")
            with args.input_csv.open(newline="", encoding="utf-8-sig") as source:
                weather = read_weather(source)
            if args.policy == "rainfed":
                policy = RainfedPolicy()
            elif args.policy == "prescribed":
                policy = PrescribedPolicy()
            elif args.policy == "interval":
                policy = IntervalPolicy(args.interval_days, args.depth)
            else:
                policy = ThresholdPolicy(args.trigger, args.target)
            results = simulate(
                weather,
                total_available_water_mm=args.taw,
                initial_water_fraction=args.initial_water_fraction,
                depletion_fraction=args.depletion_fraction,
                policy=policy,
                seasonal_budget_mm=args.budget,
                max_daily_irrigation_mm=args.daily_cap,
                runoff_fraction=args.runoff_fraction,
            )
            if args.output:
                with args.output.open("w", newline="", encoding="utf-8") as out:
                    write_results(results, out)
            else:
                write_results(results, sys.stdout)
            summary = summarize(results)
            if args.summary_json:
                args.summary_json.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            print(
                f"Days: {summary['days']} | Actual ETc: {summary['actual_etc_mm']:.1f} mm | "
                f"Irrigation: {summary['irrigation_mm']:.1f} mm | ET deficit: {100 * summary['et_deficit_fraction']:.1f}% | "
                f"Balance error: {summary['max_abs_daily_balance_error_mm']:.2e} mm",
                file=sys.stderr,
            )
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    return 0
