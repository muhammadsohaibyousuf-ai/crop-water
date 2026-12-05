"""Portable HTML/SVG reporting using only the Python standard library."""

from __future__ import annotations

import csv
import hashlib
import html
import json
from dataclasses import asdict
from pathlib import Path

from .analysis import compare, search_policies, sensitivity
from .io import read_weather, write_results
from .model import summarize

COLORS = ("#64748b", "#ca8a04", "#0284c7", "#dc2626", "#059669")


def line_chart(series: dict[str, list[float]], dates: list[str], title: str, ylabel: str) -> str:
    width, height, left, right, top, bottom = 960, 360, 72, 24, 40, 75
    plot_w, plot_h = width - left - right, height - top - bottom
    maximum = max(1.0, max(value for values in series.values() for value in values)) * 1.08
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">',
        f"<title>{html.escape(title)}</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="system-ui,sans-serif" font-size="12" fill="#475569">',
        f'<text x="{left}" y="23" font-size="16" font-weight="600">{html.escape(title)}</text>',
    ]
    for index in range(5):
        y = top + plot_h * index / 4
        value = maximum * (1 - index / 4)
        parts += [
            f'<path d="M{left},{y} H{width - right}" stroke="#e2e8f0"/>',
            f'<text x="{left - 8}" y="{y + 4}" text-anchor="end">{value:.0f}</text>',
        ]
    parts.append(
        f'<text transform="translate(18,{top + plot_h / 2}) rotate(-90)" text-anchor="middle">{html.escape(ylabel)}</text>'
    )
    for index in sorted(set((0, len(dates) // 3, 2 * len(dates) // 3, len(dates) - 1))):
        x = left + index * plot_w / max(1, len(dates) - 1)
        parts.append(f'<text x="{x}" y="{top + plot_h + 23}" text-anchor="middle">{dates[index]}</text>')
    for index, (name, values) in enumerate(series.items()):
        points = " ".join(
            f"{left + i * plot_w / max(1, len(values) - 1):.2f},{top + plot_h * (1 - value / maximum):.2f}"
            for i, value in enumerate(values)
        )
        color = COLORS[index % len(COLORS)]
        parts += [
            f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>',
            f'<rect x="{left + index * 170}" y="{height - 21}" width="12" height="3" fill="{color}"/>',
            f'<text x="{left + 17 + index * 170}" y="{height - 16}">{html.escape(name)}</text>',
        ]
    return "".join(parts) + "</g></svg>"


def tradeoff_chart(candidates: list) -> str:
    xmax = max(1, max(c.summary["storage_adjusted_irrigation_mm"] for c in candidates)) * 1.05
    ymax = max(0.06, max(c.summary["et_deficit_fraction"] for c in candidates)) * 1.05
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 370" role="img" aria-label="Finite policy search: water use versus ET deficit">',
        "<title>Finite policy search: water use versus ET deficit</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="system-ui,sans-serif" font-size="12" fill="#475569">',
        '<text x="72" y="24" font-size="16" font-weight="600">Finite policy search</text>',
    ]
    for i in range(5):
        y = 45 + 245 * i / 4
        x = 72 + 860 * i / 4
        parts += [
            f'<path d="M72,{y} H932" stroke="#e2e8f0"/>',
            f'<text x="64" y="{y + 4}" text-anchor="end">{100 * ymax * (1 - i / 4):.0f}%</text>',
            f'<text x="{x}" y="312" text-anchor="middle">{xmax * i / 4:.0f}</text>',
        ]
    for c in candidates:
        x = 72 + 860 * c.summary["storage_adjusted_irrigation_mm"] / xmax
        y = 45 + 245 * (1 - c.summary["et_deficit_fraction"] / ymax)
        color = "#059669" if c.feasible else "#94a3b8"
        label = (
            f"Trigger {c.trigger_fraction}, target {c.target_fraction}, budget {c.budget_mm} mm; feasible={c.feasible}"
        )
        parts.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{color}" opacity="0.65"><title>{label}</title></circle>'
        )
    parts += [
        '<text x="490" y="339" text-anchor="middle">Irrigation + initial storage − final storage (mm)</text>',
        '<text transform="translate(18,165) rotate(-90)" text-anchor="middle">Seasonal ET deficit (%)</text>',
        '<text x="72" y="362">Green: ET deficit ≤5% and final storage ≥48 mm. Grey: constraint not met.</text>',
    ]
    return "".join(parts) + "</g></svg>"


def write_table(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_report(weather_path: Path, output_dir: Path) -> dict:
    artifact_names = {
        "report.html",
        "summary.json",
        "comparison.csv",
        "policy_search.csv",
        "sensitivity.csv",
        "storage.svg",
        "irrigation.svg",
        "tradeoff.svg",
    }
    artifact_names.update(
        name + "_daily.csv" for name in ("rainfed", "fixed_interval", "threshold", "budget_limited", "grid_selected")
    )
    if weather_path.resolve() in {(output_dir / name).resolve() for name in artifact_names}:
        raise ValueError("weather input must not be a report output path; choose a different output directory")
    with weather_path.open(newline="", encoding="utf-8") as source:
        weather = read_weather(source)
    input_hash = hashlib.sha256(weather_path.read_bytes()).hexdigest()
    provenance = "User-provided daily weather CSV; provenance not independently verified."
    metadata_path = weather_path.with_suffix(".metadata.json")
    if metadata_path.exists():
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("derived_sha256") != input_hash:
            raise ValueError(
                "weather CSV checksum does not match its provenance metadata; rebuild or correct the metadata"
            )
        provenance = metadata.get("source", provenance)
    best, candidates = search_policies(weather)
    runs = compare(weather, best)
    summaries = {name: summarize(rows) for name, rows in runs.items()}
    scenarios = sensitivity(weather, best) if best is not None else []
    output_dir.mkdir(parents=True, exist_ok=True)
    if best is None:
        for name in ("sensitivity.csv", "grid_selected_daily.csv"):
            (output_dir / name).unlink(missing_ok=True)
    for name, rows in runs.items():
        with (output_dir / (name.lower().replace(" ", "_") + "_daily.csv")).open(
            "w", newline="", encoding="utf-8"
        ) as out:
            write_results(rows, out)
    write_table(output_dir / "comparison.csv", [dict(policy=name, **summary) for name, summary in summaries.items()])
    write_table(
        output_dir / "policy_search.csv",
        [
            dict(
                trigger_fraction=c.trigger_fraction,
                target_fraction=c.target_fraction,
                budget_mm=c.budget_mm,
                feasible=c.feasible,
                **c.summary,
            )
            for c in candidates
        ],
    )
    if scenarios:
        write_table(output_dir / "sensitivity.csv", scenarios)
    report = dict(
        input_file=weather_path.name,
        input_sha256=input_hash,
        provenance=provenance,
        settings=dict(
            taw_mm=120,
            initial_water_fraction=1,
            physiological_depletion_fraction=0.55,
            runoff_fraction=0,
            daily_irrigation_cap_mm=40,
            maximum_et_deficit_fraction=0.05,
            minimum_final_storage_mm=48,
        ),
        search=dict(
            candidates=len(candidates),
            feasible=sum(c.feasible for c in candidates),
            selected=asdict(best) if best else None,
        ),
        comparison=summaries,
        sensitivity_scenarios=len(scenarios),
        sensitivity_et_deficit_range=[
            min(s["et_deficit_fraction"] for s in scenarios),
            max(s["et_deficit_fraction"] for s in scenarios),
        ]
        if scenarios
        else None,
    )
    (output_dir / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    dates = [day.date for day in weather]
    charts = {
        "storage.svg": line_chart(
            {name: [day.soil_water_mm for day in rows] for name, rows in runs.items()},
            dates,
            "Daily plant-available soil water",
            "Storage (mm)",
        ),
        "irrigation.svg": line_chart(
            {name: _cumulative([day.irrigation_mm for day in rows]) for name, rows in runs.items()},
            dates,
            "Cumulative net irrigation",
            "Irrigation (mm)",
        ),
        "tradeoff.svg": tradeoff_chart(candidates),
    }
    for name, chart in charts.items():
        (output_dir / name).write_text(chart + "\n", encoding="utf-8")
    table_rows = "".join(
        f'<tr><th scope="row">{html.escape(name)}</th><td>{s["irrigation_mm"]:.1f}</td>'
        f"<td>{s['storage_adjusted_irrigation_mm']:.1f}</td><td>{100 * s['et_deficit_fraction']:.1f}%</td>"
        f"<td>{s['stress_days']}</td><td>{s['final_storage_mm']:.1f}</td></tr>"
        for name, s in summaries.items()
    )
    selected_text = (
        f"Trigger {best.trigger_fraction:.2f}, target depletion {best.target_fraction:.2f}, "
        f"seasonal cap {best.budget_mm:.0f} mm."
        if best
        else "No policy satisfies the constraints on this grid."
    )
    sensitivity_text = (
        f"The selected policy is held fixed in 27 combinations of ±20% soil capacity, ET0, and rainfall. "
        f"ET deficit spans {100 * report['sensitivity_et_deficit_range'][0]:.1f}%–"
        f"{100 * report['sensitivity_et_deficit_range'][1]:.1f}%. These are scenario bounds, not confidence intervals."
        if scenarios
        else "Sensitivity is omitted because no feasible policy was found."
    )
    sensitivity_link = (
        '<a href="sensitivity.csv">Sensitivity CSV</a>' if scenarios else "Sensitivity: no feasible policy"
    )
    body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Crop-water | Irrigation scenario study</title><style>
:root{{font-family:system-ui,sans-serif;color:#18332f;background:#eef4f2;line-height:1.6}}
*{{box-sizing:border-box}}code{{overflow-wrap:anywhere}}
body{{max-width:1080px;margin:auto;padding:32px 20px}}header{{padding:32px;background:#123d34;color:white;border-radius:16px}}
h1{{font-size:clamp(2rem,5vw,3.3rem);line-height:1.1;margin:12px 0}}h2{{line-height:1.3}}.tag{{letter-spacing:.15em;text-transform:uppercase;font-size:.78rem}}
section{{background:white;padding:24px;border-radius:14px;margin-top:20px}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-top:20px}}
.card{{padding:18px;background:#e0eee8;border-radius:10px}}.card strong{{display:block;font-size:1.7rem}}svg{{width:100%;height:auto}}
.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:.93rem}}th,td{{padding:12px;border-bottom:1px solid #dce5e0;text-align:right}}
th:first-child{{text-align:left}}p{{max-width:85ch}}a{{color:#006d62}}code{{background:#eef4f2;padding:2px 5px;border-radius:4px}}footer{{padding:24px 4px;color:#536a64}}
</style></head><body><header><div class="tag">Computational mathematics · reproducible experiment</div>
<h1>Water decisions,<br>modeled trade-offs.</h1><p>A reproducible irrigation scenario study with a transparent daily soil-water model.</p>
<p>{dates[0]} → {dates[-1]} · {len(weather)} daily records · Python standard library</p></header>
<div class="cards"><div class="card">Rainfall<strong>{summaries["Rainfed"]["rain_mm"]:.1f} mm</strong></div>
<div class="card">Potential crop ET<strong>{summaries["Rainfed"]["potential_etc_mm"]:.1f} mm</strong></div>
<div class="card">Policies searched<strong>{len(candidates)}</strong></div>
<div class="card">Feasible candidates<strong>{sum(c.feasible for c in candidates)}</strong></div></div>
<section><h2>The question</h2><p>Which threshold policy uses the least storage-adjusted irrigation while keeping seasonal ET deficit ≤5% and ending with at least 48 mm of available soil water?</p>
<p><strong>Data:</strong> {html.escape(provenance)} Input: {html.escape(weather_path.name)}. The bundled Lahore wheat example uses temperature-based Hargreaves ET0 and assumed crop stages and soil properties. This is a retrospective scenario study, not a field-validated irrigation prescription.</p></section>
<section><h2>Policy comparison</h2><p>All runs start with 120 mm available storage and share a 40 mm/day net irrigation cap. Automatic policies use the current day's rain and ET0. Fixed interval applies 30 mm every 14 days, beginning on day one. Budget limited has a 100 mm seasonal cap.</p>
<div class="scroll"><table><thead><tr><th>Policy</th><th>Irrigation (mm)</th><th>Storage-adjusted (mm)</th><th>ET deficit</th><th>Stress days</th><th>Final storage (mm)</th></tr></thead><tbody>{table_rows}</tbody></table></div>
<p>Storage-adjusted irrigation = applied irrigation + initial storage − final storage. ET deficit measures unmet modeled water demand; it is not a yield-loss estimate.</p></section>
<section><h2>Storage through the season</h2>{charts["storage.svg"]}</section>
<section><h2>Water applied</h2>{charts["irrigation.svg"]}</section>
<section><h2>Constrained policy search</h2><p>{selected_text} The search evaluates a finite grid on the same historical season; it does not establish a globally optimal schedule or out-of-sample performance.</p>{charts["tradeoff.svg"]}</section>
<section><h2>How sensitive is the result?</h2><p>{sensitivity_text}</p>
<p>Model verification includes a published FAO-56 worked example, hand calculations, and daily/seasonal conservation checks. Root depth is fixed; there is no crop growth, yield, groundwater, or soil-layer model. Case-study runoff is assumed zero.</p></section>
<section><h2>Reproduce and inspect</h2><p>From the repository root: <code>python -m cropwater demo --out results</code>.</p>
<p><a href="summary.json">Summary JSON</a> · <a href="comparison.csv">Comparison CSV</a> · <a href="policy_search.csv">Every candidate</a> · {sensitivity_link}</p>
<p>Source input SHA-256: <code>{report["input_sha256"]}</code></p>
<p>Sources: <a href="https://power.larc.nasa.gov/docs/services/api/temporal/daily/">NASA POWER API</a> · <a href="https://www.fao.org/4/X0490E/x0490e07.htm">FAO-56 weather methods</a> · <a href="https://www.fao.org/4/X0490E/x0490e0b.htm">Crop coefficients</a> · <a href="https://www.fao.org/4/X0490E/x0490e0e.htm">Water balance</a>.</p></section>
<footer>Crop-water · Muhammad Sohaib Yousuf · Educational scientific software. Results depend on assumptions and inputs.</footer></body></html>"""
    (output_dir / "report.html").write_text(body + "\n", encoding="utf-8")
    return report


def _cumulative(values: list[float]) -> list[float]:
    total = 0.0
    result = []
    for value in values:
        total += value
        result.append(total)
    return result
