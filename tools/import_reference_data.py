"""Import province coordinates and the supplied EGAT national capacity series.

Run from the repository root with the EGAT CSV path as the sole argument.
The EGAT data is reference context, never an ML training label.
"""

import json
import shutil
import sys
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NAMES_URL = "https://raw.githubusercontent.com/thailand-geography-data/thailand-geography-json/main/src/provinces.json"
COORDS_URL = "https://raw.githubusercontent.com/open-admin-data/thailand-administrative-divisions/main/data/all-province.json"


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python tools/import_reference_data.py <egat-csv>")
    source = Path(sys.argv[1])
    if not source.is_file():
        raise SystemExit(f"EGAT CSV not found: {source}")

    with urllib.request.urlopen(NAMES_URL, timeout=30) as response:
        names = json.load(response)
    with urllib.request.urlopen(COORDS_URL, timeout=30) as response:
        coords = json.load(response)
    by_code = {str(item["id"]): item for item in coords}
    existing_path = ROOT / "backend/app/data/locations_th.json"
    existing = {item["province_code"]: item for item in json.loads(existing_path.read_text(encoding="utf-8"))}
    locations = []
    for item in names:
        code = str(item["provinceCode"])
        old = existing.get(code)
        point = by_code[code]["geo"]
        locations.append({
            "province_code": code,
            "province_name_th": item["provinceNameTh"],
            "latitude": old["latitude"] if old else float(point["lat"]),
            "longitude": old["longitude"] if old else float(point["lon"]),
        })
    if len(locations) != 77 or len({row["province_code"] for row in locations}) != 77:
        raise SystemExit("Province source did not yield 77 unique codes")
    existing_path.write_text(json.dumps(locations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for destination in (ROOT / "data/raw/egat/contract_capacity_annual_2512_2568.csv", ROOT / "backend/app/data/egat_contract_capacity_annual.csv"):
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    print("Imported 77 provinces and EGAT annual national capacity CSV")


if __name__ == "__main__":
    main()
