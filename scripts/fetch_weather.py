"""Optional refresh of the archived NASA response; never needed to run demo.

Usage from repository root: python scripts/fetch_weather.py --output path.json
Downloads to the specified new path so the committed snapshot is preserved.
"""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cropwater.prepare import POWER_URL  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError("output exists; choose a new path to preserve the snapshot")
        with urllib.request.urlopen(POWER_URL, timeout=60) as response:
            raw = response.read()
        payload = json.loads(raw)
        if "properties" not in payload:
            raise ValueError("NASA response does not contain meteorological data")
        with args.output.open("xb") as out:
            out.write(raw)
        print(args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
