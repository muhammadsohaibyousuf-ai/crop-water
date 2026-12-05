# Verification

Run `python -m unittest discover -v` from the repository root.

| Evidence | What it checks | Acceptance |
| --- | --- | --- |
| FAO-56 Chapter 8 Example 37 | Ten daily tomato depletion values, no irrigation/rain | Within 0.1 mm of rounded published values |
| FAO-56 Chapter 3 Example 8 | Ra on day 246 at 20°S | Within 0.1 MJ/m²/day of published 32.2 |
| Independent hand calculations | Rain storage, drainage after ET, runoff, prescribed input, supply caps | Exact or floating-point equality |
| 400-day seeded inputs, three policies | Bounds, daily conservation, seasonal conservation, budget | Daily residual <1e-10 mm; seasonal <1e-9 mm |
| Hargreaves units | Conversion of Ra energy to equivalent evaporation | Within 0.02 mm/day of rounded-reference hand calculation |
| Data preparation | Archived NASA response to derived CSV | Byte-identical CSV and recorded checksum |
| Policy search | Constraints, finite-grid minimum, explicit infeasibility | Best feasible objective; None if none feasible |
| Report | Parseable SVG, same-process deterministic output, conservation | Artifacts regenerate identically |
| CLI/CSV | Redirectable output, errors, input-file protection | Exit 0 on valid input; exit 2 without traceback on expected input errors |

An additional `python scripts/check_reproducibility.py` rebuilds the committed
case study in a temporary directory and compares its data bytes and numerical
summary (rounding floats to nine decimal places for platform math differences).

CI runs on Linux and Windows with Python 3.10 and 3.12. Runtime and tests use
only Python's standard library. Packaging is smoke-tested by installing into
the CI environment and invoking the `cropwater` console entry point.

Source references: [FAO weather examples](https://www.fao.org/4/X0490E/x0490e07.htm)
and [FAO water-stress example](https://www.fao.org/4/X0490E/x0490e0e.htm).
Verification against equations/examples is distinct from validation against
independent farm observations; the latter has not been performed.
