# Lahore wheat scenario: interpretation

The archived 165-day season lets us ask a limited computational question:
how do irrigation rules trade applied water, modeled ET deficit, and final
storage under one common weather sequence and soil/crop scenario?

The full [comparison](../results/comparison.csv) includes rainfed, fixed-interval,
threshold, and budget-limited runs. The selected policy is a finite-grid result;
all [168 candidates](../results/policy_search.csv) are retained for inspection.

## Findings

- Rainfed starts with a full bucket but develops substantial modeled ET deficit.
- A 30 mm/14-day schedule applies 360 mm, including irrigation on the first day
  when soil is already assumed full. This intentionally simple baseline can
  waste water through drainage. It is **not measured local farmer practice**.
- A responsive threshold policy applies 320 mm and has zero modeled ET deficit
  here, ending wetter than the other irrigated cases.
- The grid-selected policy applies about 266.3 mm with 2.3% ET deficit and
  58.3 mm final storage. It meets the stated 5%/48 mm constraints.

Applied irrigation is about 16.8% lower than the threshold baseline, but the
selected policy finishes with less stored water and accepts some ET deficit.
On the storage-adjusted metric the reduction is only about **3.0%**. A headline
claim of equivalent crop performance or field water savings would therefore be
unsupported. ET deficit is a water-demand proxy; the model has no yield module.

## Robustness and evidence limits

The same chosen policy across 27 combinations of ±20% TAW, rain, and ET0 gives
roughly 1.4%–12.9% ET deficit. Some perturbed scenarios violate the nominal
5% constraint. This illustrates why a single-season optimum is not a robust
operating recommendation. No policy is re-tuned during this sensitivity check.

The historical weather is real gridded data, but crop coefficients, planting
date, soil capacity, and starting water are assumed. Temperature-only ET0 is
uncalibrated; fixed rooting depth is particularly restrictive early in a season.
Neither soil moisture nor actual ET is independently observed in this study.

Published worked-example agreement verifies numerical implementation; it does
not validate the Lahore scenario physically. Useful follow-up research would
use a second season held out during selection, compare Hargreaves with
Penman–Monteith ET0, and calibrate/evaluate against local measurements.

## Reproduce

```bash
python -m cropwater prepare
python -m cropwater demo
python scripts/check_reproducibility.py
```

The generated HTML report, CSVs, SVGs, and summary JSON are committed alongside
the source. See [methods](METHODS.md) and [data provenance](../data/README.md).
