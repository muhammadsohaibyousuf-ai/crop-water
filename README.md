# Crop-water: reproducible irrigation experiments

[![Tests](https://github.com/muhammadsohaibyousuf-ai/crop-water/actions/workflows/tests.yml/badge.svg)](https://github.com/muhammadsohaibyousuf-ai/crop-water/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Runtime dependencies: zero](https://img.shields.io/badge/runtime_dependencies-zero-059669)

**A daily soil-water model, a real-weather Lahore case study, and a constrained
search for irrigation policies.** Built for learning scientific computing,
conservation laws, optimization, and reproducible numerical experiments.

The model tracks available root-zone water, crop evapotranspiration (ET), water
stress, runoff, drainage, and irrigation. It compares five management scenarios,
evaluates 168 policy candidates, and tests 27 sensitivity scenarios. Results
include machine-readable CSV/JSON and a portable HTML report with charts.

![Daily soil-water storage for five irrigation scenarios](results/storage.svg)

## Run in one command

Install **Python 3.10 or newer**, download or clone this repository, and open a
terminal in its folder. No API key, network connection, or extra Python package
is required for the archived case study.

```bash
python -m cropwater demo
```

Open **[results/report.html](results/report.html)** in your browser from the
downloaded folder. GitHub displays its source; download the repository to view
the report. On Windows, double-click **run_demo.bat** to generate and open it.

```bash
git clone https://github.com/muhammadsohaibyousuf-ai/crop-water.git
cd crop-water
python -m cropwater demo
python -m unittest discover -v
```

If your system names Python `python3`, use that command instead. Optional CLI
installation: `python -m pip install .`, then `cropwater --help`. The demo's
default data paths are relative to the repository root; from another directory,
pass `--weather /path/to/weather.csv --out /path/to/results` explicitly.

## Case study: illustrative wheat near Lahore

**Question:** Which policy minimizes storage-adjusted irrigation while keeping
modeled seasonal ET deficit at or below 5% and final available storage at or
above 48 mm?

- Weather: **15 November 2023–27 April 2024**, 165 days of archived NASA POWER
  gridded temperature and rainfall at 31.5204°N, 74.3587°E.
- ET0: **Hargreaves temperature-based estimate**, not measured or
  Penman–Monteith ET0. Crop stages, coefficients, and soil properties are stated
  assumptions guided by FAO-56, not local field measurements.
- Shared settings: 120 mm capacity, initially full, physiological depletion
  fraction 0.55, zero assumed runoff, 40 mm/day net irrigation cap.

| Policy | Net irrigation (mm) | Storage-adjusted (mm) | ET deficit | Final storage (mm) |
| --- | ---: | ---: | ---: | ---: |
| Rainfed | 0.0 | 98.9 | 52.4% | 21.1 |
| 30 mm every 14 days | 360.0 | 427.0 | 3.5% | 53.0 |
| Threshold refill | 320.0 | 338.3 | 0.0% | 101.7 |
| Threshold, 100 mm budget | 100.0 | 198.6 | 30.5% | 21.4 |
| Grid-selected policy | 266.3 | 328.0 | 2.3% | 58.3 |

Storage-adjusted irrigation is **I + initial storage − final storage**. Reporting
this alongside applied water prevents a policy from looking efficient solely
because it finishes with drier soil. ET deficit is unmet modeled water demand,
**not a prediction of crop yield loss**.

The selected policy uses trigger depletion 0.65, target depletion 0.45, and a
300 mm seasonal cap. It is best only on the specified finite grid and historical
season. Keeping that policy fixed while varying capacity, ET0, and rain by ±20%
produces ET deficits of approximately **1.4%–12.9%**; performance is sensitive
to the assumptions. These are scenario ranges, not confidence intervals.

Inspect [every candidate](results/policy_search.csv), [daily results and summary](results/summary.json),
[sensitivity scenarios](results/sensitivity.csv), and the [case-study discussion](docs/CASE_STUDY.md).

## Use your own weather

```csv
date,rain_mm,et0_mm,kc
2026-06-01,4,5.2,0.45
2026-06-02,0,5.4,0.50
```

| Column | Meaning | Unit |
| --- | --- | --- |
| `date` | Consecutive daily date, `YYYY-MM-DD` | — |
| `rain_mm` | Total daily rainfall | mm/day |
| `et0_mm` | Reference ET supplied by the user | mm/day |
| `kc` | Single crop coefficient | — |
| `irrigation_mm` (optional) | Prescribed **net** irrigation, used only by `--policy prescribed` | mm/day |

Input must have consecutive dates, finite non-negative numbers, and no missing
required values. Gaps, duplicates, and invalid data produce clear errors.

```bash
# Threshold management with a seasonal budget and daily delivery limit
python -m cropwater simulate example_weather.csv --taw 120 --policy threshold --trigger 0.5 --target 0 --budget 200 --daily-cap 30 -o daily.csv --summary-json summary.json

# Rainfed drought analysis
python -m cropwater simulate example_weather.csv --policy rainfed -o rainfed.csv

# Replay measured/planned net irrigation from an optional irrigation_mm column
python -m cropwater simulate your_weather.csv --policy prescribed -o daily.csv

# Original entry point remains available
python crop_water.py example_weather.csv --taw 120

# Generate the full policy comparison for a different CSV
python -m cropwater demo --weather your_weather.csv --out custom_results
```

Daily CSV goes to stdout or `-o`; the human-readable summary goes to stderr so
redirected CSV remains valid. The automatic policies use the current day's rain
and ET0 as known inputs. `--depletion-fraction` controls **physiological stress**;
`--trigger` and `--target` control **management decisions** independently.

Python API:

```python
from cropwater import WeatherDay, simulate, summarize
from cropwater.model import RainfedPolicy

weather = [WeatherDay("2026-06-01", rain_mm=0, et0_mm=5, kc=1.0)]
daily = simulate(weather, total_available_water_mm=120, policy=RainfedPolicy())
print(summarize(daily))
```

## Scientific verification and reproduction

```bash
python -m unittest discover -v
python -m cropwater prepare
python -m cropwater demo
python scripts/check_reproducibility.py
```

The tests reproduce **FAO-56 Example 37** (ten-day tomato depletion) and
**Example 8** (extraterrestrial radiation), check independent hand calculations,
and verify storage bounds and daily/seasonal mass conservation over randomized
multi-season inputs. They also exercise irrigation caps, drought, CSV/CLI errors,
data processing, infeasible searches, and deterministic report generation.
GitHub Actions runs checks on Linux and Windows, with Python 3.10 and 3.12.

See [methods and equations](docs/METHODS.md), [data provenance](data/README.md),
[verification details](docs/VERIFICATION.md), and [release notes](CHANGELOG.md).

## Cite this software

Yousuf, M. S. (2026). *Crop-water: Daily soil-water balance and irrigation policy
experiments* (Version 1.0.0) [Computer software]. GitHub.
https://github.com/muhammadsohaibyousuf-ai/crop-water

Use **Cite this repository** on GitHub for APA/BibTeX metadata, or read
[CITATION.cff](CITATION.cff) and the [citation and academic-use notes](docs/CITING.md).
This is a public software output with AI-assisted implementation and review,
not a peer-reviewed paper. No DOI has been issued for it yet.

## Scope

This is educational research software, **not a calibrated field-management
tool**. It uses a fixed-depth single bucket and a single crop coefficient.
It does not simulate crop growth, yields, capillary rise, layered soils, or
irrigation application efficiency. Optional runoff is a fixed fraction of rain.
The single stress coefficient also scales soil evaporation, a simplification
relative to a dual-coefficient model. Search results are retrospective and have
not been tested on an independent season or validated against field sensors.

Developed by Muhammad Sohaib Yousuf with AI-assisted implementation and review.
Code and original documentation: [MIT](LICENSE). Data and reference attribution
are documented separately.
