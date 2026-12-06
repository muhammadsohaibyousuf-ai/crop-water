# Crop-water v1.0.0

Public educational research software for daily root-zone water balance and
irrigation-policy experiments. Implementation and review were AI-assisted.

## Included

- Rainfed, prescribed, interval, threshold, and supply-limited irrigation.
- An archived 165-day NASA POWER Lahore weather case study.
- A finite search across 168 management-policy candidates and 27 sensitivity scenarios.
- Reproducible offline HTML/SVG reports, CSV/JSON outputs, methods, and provenance.
- 39 automated tests, including published FAO worked examples and conservation checks.
- Python 3.10+, no third-party runtime dependencies, and a Windows demo launcher.
- CITATION.cff metadata for software citation.

## Run

Download and extract the source archive, open a terminal in its folder, and run:

```bash
python -m cropwater demo
```

Open results/report.html in a browser. Windows users can double-click run_demo.bat.

## Citation and evidence limits

Yousuf, M. S. (2026). *Crop-water: Daily soil-water balance and irrigation policy
experiments* (Version 1.0.0) [Computer software]. GitHub.

This is a software release, not a peer-reviewed paper. The agricultural scenario
uses estimated ET0 and assumed crop/soil parameters; it has not been calibrated
or validated against field measurements. No field water savings or yield gains
are established. No DOI has been issued for this release yet.
