"""Download and prepare measured residential PV data from NREL PVDAQ.

The output contains hourly measured power for small PV systems.  It is kept
separate from the former UNISOLAR dataset so the supported kWp range is based
on residential observations, not on synthetic capacity scaling.
"""

from __future__ import annotations

import argparse
import io
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd


BUCKET = "https://oedi-data-lake.s3.amazonaws.com"
# QA-passed, small NREL systems with minute-level measured power and irradiance.
# The capacities are the DC nameplate values published in PVDAQ metadata.
SYSTEM_CAPACITY_KWP = {4: 1.0, 10: 1.12, 1289: 1.82, 33: 2.4, 1208: 2.7135081, 50: 6.0, 51: 6.0}


def list_keys(system_id: int) -> list[str]:
    prefix = f"pvdaq/csv/pvdata/system_id={system_id}/"
    token: str | None = None
    keys: list[str] = []
    while True:
        query = {"list-type": "2", "prefix": prefix, "max-keys": "1000"}
        if token:
            query["continuation-token"] = token
        with urllib.request.urlopen(f"{BUCKET}/?{urllib.parse.urlencode(query)}", timeout=60) as response:
            root = ET.fromstring(response.read())
        namespace = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
        keys.extend(node.text for node in root.findall("s3:Contents/s3:Key", namespace) if node.text)
        next_node = root.find("s3:NextContinuationToken", namespace)
        if next_node is None or not next_node.text:
            return sorted(key for key in keys if key.endswith(".csv"))
        token = next_node.text


def evenly_spaced(keys: list[str], count: int) -> list[str]:
    if len(keys) <= count:
        return keys
    positions = np.linspace(0, len(keys) - 1, count, dtype=int)
    return [keys[position] for position in sorted(set(positions.tolist()))]


def find_column(columns: list[str], terms: tuple[str, ...]) -> str | None:
    lowered = {column: column.lower() for column in columns}
    for term in terms:
        matches = [column for column, value in lowered.items() if term in value]
        if matches:
            return matches[0]
    return None


def read_day(key: str, system_id: int, capacity_kwp: float) -> pd.DataFrame | None:
    url = f"{BUCKET}/{urllib.parse.quote(key, safe='/=')}"
    with urllib.request.urlopen(url, timeout=60) as response:
        frame = pd.read_csv(io.BytesIO(response.read()))
    time_column = find_column(frame.columns.tolist(), ("measured_on", "timestamp", "date"))
    power_column = find_column(frame.columns.tolist(), ("ac_power", "dc_power", "power"))
    irradiance_column = find_column(frame.columns.tolist(), ("poa_irradiance", "ghi", "irradiance"))
    if not time_column or not power_column or not irradiance_column:
        return None
    measured = pd.DataFrame({
        "ts": pd.to_datetime(frame[time_column], errors="coerce"),
        "power": pd.to_numeric(frame[power_column], errors="coerce"),
        "ghi_wm2": pd.to_numeric(frame[irradiance_column], errors="coerce"),
    }).dropna()
    if measured.empty:
        return None
    # PVDAQ channels are normally W; tolerate a kW channel using the nameplate.
    positive_q99 = float(measured.power.clip(lower=0).quantile(0.99))
    measured["power_kw"] = measured.power / 1000 if positive_q99 > capacity_kwp * 5 else measured.power
    measured["power_kw"] = measured.power_kw.clip(lower=0, upper=capacity_kwp * 1.5)
    measured["ghi_wm2"] = measured.ghi_wm2.clip(lower=0)
    measured = measured.set_index("ts").sort_index()
    hourly = measured.resample("1h").agg(power_kw=("power_kw", "mean"), ghi_wm2=("ghi_wm2", "mean"))
    hourly = hourly.dropna()
    hourly["system_id"] = system_id
    hourly["capacity_kwp"] = capacity_kwp
    return hourly.reset_index()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--files-per-system", type=int, default=120)
    args = parser.parse_args()
    parts: list[pd.DataFrame] = []
    report: dict[str, dict] = {}
    for system_id, capacity in SYSTEM_CAPACITY_KWP.items():
        keys = evenly_spaced(list_keys(system_id), args.files_per_system)
        accepted = 0
        with ThreadPoolExecutor(max_workers=12) as pool:
            futures = {pool.submit(read_day, key, system_id, capacity): key for key in keys}
            for future in as_completed(futures):
                try:
                    day = future.result()
                except Exception as exc:  # one damaged remote file must not discard a system
                    print(f"skip {futures[future]}: {exc}")
                    continue
                if day is not None and len(day) >= 12:
                    parts.append(day)
                    accepted += 1
        report[str(system_id)] = {"capacity_kwp": capacity, "selected_files": len(keys), "accepted_files": accepted}
        print(f"system {system_id} ({capacity:g} kWp): {accepted}/{len(keys)} days")
    if not parts:
        raise RuntimeError("PVDAQ download produced no usable measured rows")
    output = pd.concat(parts, ignore_index=True).sort_values(["ts", "system_id"])
    output["hour_sin"] = np.sin(2 * np.pi * output.ts.dt.hour / 24)
    output["hour_cos"] = np.cos(2 * np.pi * output.ts.dt.hour / 24)
    output["day_sin"] = np.sin(2 * np.pi * output.ts.dt.day_of_year / 365.25)
    output["day_cos"] = np.cos(2 * np.pi * output.ts.dt.day_of_year / 365.25)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(args.output, index=False)
    report["summary"] = {
        "rows": len(output),
        "systems": int(output.system_id.nunique()),
        "capacity_kwp_range": [float(output.capacity_kwp.min()), float(output.capacity_kwp.max())],
        "source": "NREL PVDAQ / OEDI",
        "license": "CC BY 4.0",
    }
    args.output.with_suffix(".report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"saved {len(output)} rows to {args.output}")


if __name__ == "__main__":
    main()
