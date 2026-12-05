# Changelog

## 1.0.0 — 2026-12-05

- Corrected drainage timing: ET is deducted before excess water drains.
- Replaced the inconsistent original rain/drainage test with full and empty
  initial-state cases and added published-reference verification.
- Separated physical water balance from rainfed, prescribed, fixed-interval,
  and threshold policies; added daily/seasonal supply constraints.
- Separated management trigger/target from physiological stress threshold.
- Added conservation residuals, ET deficit, requested/applied water, and
  storage-adjusted seasonal comparisons.
- Added strict daily-date and numerical input validation.
- Kept the original script/API imports and added an installable package/CLI.
- Fixed stdout CSV contamination by sending summaries to stderr.
- Archived a NASA POWER Lahore season with checksums and deterministic
  preprocessing, finite policy search, and sensitivity analysis.
- Added portable HTML/SVG reports, results, methods, references, and CI.

### Compatibility notes

Numerical results intentionally differ from the original model: irrigation is
applied before ET rather than as an end-of-day automatic refill, and drainage
follows ET. Dates must now be ISO and consecutive. The original `simulate`
keyword arguments remain, with an optional explicit policy. `DayResult` now
has additional diagnostic fields. CLI `--depletion-fraction` controls only the
physiological threshold; use `--trigger` to change the management threshold.
