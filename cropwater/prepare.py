"""Turn the archived NASA POWER response into the case-study input."""

import csv
import hashlib
import json
import math
from datetime import date, timedelta
from pathlib import Path

from .weather import hargreaves_et0, wheat_kc

POWER_URL = (
    "https://power.larc.nasa.gov/api/temporal/daily/point?"
    "parameters=T2M_MAX,T2M_MIN,PRECTOTCORR&community=AG&longitude=74.3587&latitude=31.5204"
    "&start=20231115&end=20240427&format=JSON&time-standard=LST"
)


def prepare(raw_path: Path, output_path: Path) -> dict:
    if raw_path.resolve() in (output_path.resolve(), output_path.with_suffix(".metadata.json").resolve()):
        raise ValueError("raw input and prepared output paths must differ")
    raw = raw_path.read_bytes()
    payload = json.loads(raw)
    data = payload["properties"]["parameter"]
    header = payload["header"]
    if header["start"] != "20231115" or header["end"] != "20240427" or header["time_standard"] != "LST":
        raise ValueError("raw response does not match the documented case-study period/time standard")
    lon, lat = payload["geometry"]["coordinates"][:2]
    if abs(lat - 31.5204) > 0.01 or abs(lon - 74.3587) > 0.01:
        raise ValueError("raw response does not match Lahore coordinates")
    start = date(2023, 11, 15)
    rows = []
    for index in range(165):
        day = start + timedelta(days=index)
        key = day.strftime("%Y%m%d")
        try:
            tmin, tmax, rain = (float(data[name][key]) for name in ("T2M_MIN", "T2M_MAX", "PRECTOTCORR"))
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"missing or invalid NASA data for {key}") from error
        if any(not math.isfinite(v) or v == header["fill_value"] for v in (tmin, tmax, rain)) or rain < 0:
            raise ValueError(f"missing or invalid NASA data for {key}; no imputation is performed")
        # Use the requested latitude consistently; POWER rounds its response coordinates.
        et0 = hargreaves_et0(tmin, tmax, 31.5204, day)
        rows.append((day.isoformat(), f"{rain:.6f}", f"{et0:.6f}", f"{wheat_kc(index):.6f}"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("date", "rain_mm", "et0_mm", "kc"))
        writer.writerows(rows)
    raw_hash = hashlib.sha256(raw).hexdigest()
    metadata = {
        "source": "NASA POWER daily point API; gridded meteorological estimates, not field observations",
        "source_url": POWER_URL,
        "retrieved_date": "2026-12-05"
        if raw_hash == "f243eb5f119e8406fd719a536af7c0efb25740ef694aadedd21b1d0a45ddaca7"
        else "unknown; user-supplied response",
        "time_standard": "LST",
        "requested_latitude": 31.5204,
        "requested_longitude": 74.3587,
        "start": rows[0][0],
        "end": rows[-1][0],
        "days": len(rows),
        "raw_sha256": raw_hash,
        "derived_sha256": hashlib.sha256(output_path.read_bytes()).hexdigest(),
        "et0": "Hargreaves, FAO-56 eq.52 with Ra eq.21 converted by 0.408; uncalibrated",
        "crop": "Illustrative wheat: Kc 0.3/1.15/0.25, stages 25/35/65/40 days; not observed phenology",
        "missing_data": "Reject missing/fill/non-finite data; no imputation",
    }
    output_path.with_suffix(".metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata
