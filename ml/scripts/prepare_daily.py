"""B1: measured daily labels and shared weather feature contract.

Read RAW 15-minute data: hourly means lose interval/inverter completeness.
Only complete civil days in Asia/Kolkata are eligible. No filling/scaling labels.
Sensor weather in training is a proxy for forecast weather, not archived forecasts.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

FEATURES = [
    "radiation_mean_wm2",
    "radiation_max_wm2",
    "temperature_mean_c",
    "temperature_min_c",
    "temperature_max_c",
    "day_sin",
    "day_cos",
    "plant_id",
]
WEATHER_COLUMNS = ["shortwave_radiation_wm2", "temperature_2m_c"]
PLANTS = (4135001, 4136001)
PREPROCESSING_VERSION = "daily-weather-v1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )


def build_daily_features(hourly: pd.DataFrame, plant_id: int) -> pd.DataFrame:
    """Aggregate 24 hourly weather values per local day, never power predictions.

    At inference these must be forecasts available at issuance time. Caller records
    issuance time/source and reference plant. A partial current day must be rejected.
    """
    if plant_id not in PLANTS:
        raise ValueError("Unknown reference plant; capacity scaling is not supported")
    if not isinstance(hourly.index, pd.DatetimeIndex) or hourly.index.tz is None:
        raise ValueError("Weather timestamps must have an explicit local timezone")
    if (
        hourly.empty
        or hourly.index.has_duplicates
        or not hourly.index.is_monotonic_increasing
    ):
        raise ValueError("Weather must be nonempty, ordered and have unique timestamps")
    values = hourly[WEATHER_COLUMNS].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values[:, 0] < 0).any():
        raise ValueError("Weather must be finite with nonnegative radiation")
    rows, dates = [], []
    for date, group in hourly.groupby(hourly.index.normalize()):
        expected = pd.date_range(date, periods=24, freq="h")
        if not group.index.equals(expected):
            raise ValueError(
                f"Weather requires 24 complete local hours for {date.date()}"
            )
        radiation, temperature = group[WEATHER_COLUMNS[0]], group[WEATHER_COLUMNS[1]]
        angle = 2 * np.pi * date.day_of_year / 365.25
        rows.append(
            [
                radiation.mean(),
                radiation.max(),
                temperature.mean(),
                temperature.min(),
                temperature.max(),
                np.sin(angle),
                np.cos(angle),
                plant_id,
            ]
        )
        dates.append(date.strftime("%Y-%m-%d"))
    return pd.DataFrame(rows, columns=FEATURES, index=pd.Index(dates, name="date"))


def parse_timestamps(values: pd.Series) -> pd.Series:
    for fmt in ("%d-%m-%Y %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            parsed = pd.to_datetime(values, format=fmt)
            if (
                parsed.isna().any()
                or (parsed.dt.minute % 15 != 0).any()
                or (parsed.dt.second != 0).any()
            ):
                raise ValueError("Measurements must lie on the 15-minute grid")
            return parsed.dt.tz_localize("Asia/Kolkata")
        except ValueError:
            continue
    raise ValueError("Unsupported Kaggle timestamp format")


def deduplicate(frame: pd.DataFrame, keys: list[str], values: list[str]):
    """Identical duplicates are safe; conflicting duplicate keys poison the day."""
    duplicates = int(frame.duplicated(keys).sum())
    conflicts = frame.groupby(keys)[values].nunique(dropna=False).gt(1).any(axis=1)
    bad_keys = conflicts[conflicts].reset_index()[keys]
    clean = frame.drop_duplicates(keys).copy()
    clean = clean.merge(bad_keys.assign(_conflict=True), on=keys, how="left")
    clean.loc[clean["_conflict"].eq(True), values] = np.nan
    return clean.drop(columns="_conflict"), duplicates


def build_daily_dataset(input_dir: Path) -> tuple[pd.DataFrame, dict]:
    input_dir = Path(input_dir)
    if (input_dir / "Solar_Power_Generation_Data").is_dir():
        input_dir /= "Solar_Power_Generation_Data"
    generation_files = sorted(input_dir.glob("Plant_*_Generation_Data.csv"))
    if not generation_files:
        raise ValueError(
            "Raw Plant_*_Generation_Data.csv required; hourly means cannot prove complete daily labels"
        )
    report = {
        "preprocessing_version": PREPROCESSING_VERSION,
        "plants": {},
        "sources": {},
        "label_definition": "sum(measured plant AC_POWER kW over 96 complete 15-min slots) * 0.25h",
        "power_unit_basis": "Inherited A1 kW assumption; requires independent source confirmation",
        "weather_training_basis": "observed sensor weather proxy; NOT archived day-ahead forecasts",
        "timezone": "Asia/Kolkata",
        "accepted_days": 0,
        "rejected_days": 0,
    }
    records = []
    for gen_path in generation_files:
        wx_path = gen_path.with_name(
            gen_path.name.replace("Generation_Data", "Weather_Sensor_Data")
        )
        gen, weather = pd.read_csv(gen_path), pd.read_csv(wx_path)
        plant_ids = gen.PLANT_ID.unique()
        if (
            len(plant_ids) != 1
            or plant_ids[0] not in PLANTS
            or set(weather.PLANT_ID) != set(plant_ids)
        ):
            raise ValueError(
                "Generation/weather plant IDs must match known reference plant"
            )
        plant_id = int(plant_ids[0])
        if gen.SOURCE_KEY.nunique() != 22 or gen.SOURCE_KEY.isna().any():
            raise ValueError("Expected 22 identified inverters for the reference plant")
        gen["timestamp"] = parse_timestamps(gen.DATE_TIME)
        weather["timestamp"] = parse_timestamps(weather.DATE_TIME)
        gen["AC_POWER"] = pd.to_numeric(gen.AC_POWER, errors="coerce")
        for col in ("IRRADIATION", "AMBIENT_TEMPERATURE"):
            weather[col] = pd.to_numeric(weather[col], errors="coerce")
        gen, duplicate_gen = deduplicate(gen, ["timestamp", "SOURCE_KEY"], ["AC_POWER"])
        weather, duplicate_wx = deduplicate(
            weather, ["timestamp"], ["IRRADIATION", "AMBIENT_TEMPERATURE"]
        )
        gen["valid"] = np.isfinite(gen.AC_POWER) & gen.AC_POWER.ge(0)
        plant = gen.groupby("timestamp").agg(
            power_kw=("AC_POWER", "sum"),
            inverters=("SOURCE_KEY", "nunique"),
            valid=("valid", "all"),
        )
        weather = weather.set_index("timestamp")
        full_index = pd.date_range(
            plant.index.min().normalize(),
            plant.index.max().normalize() + pd.Timedelta(days=1),
            freq="15min",
            inclusive="left",
        )
        frame = plant.reindex(full_index).join(
            weather[["IRRADIATION", "AMBIENT_TEMPERATURE"]]
        )
        plant_report = {
            "duplicate_generation_rows": duplicate_gen,
            "duplicate_weather_rows": duplicate_wx,
            "accepted_days": 0,
            "rejected": [],
        }
        for day, group in frame.groupby(frame.index.normalize()):
            gen_valid = group.inverters.eq(22) & group.valid.eq(True)
            wx_values = group[["IRRADIATION", "AMBIENT_TEMPERATURE"]].to_numpy(
                dtype=float
            )
            wx_valid = np.isfinite(wx_values).all(axis=1) & (wx_values[:, 0] >= 0)
            reasons = []
            if len(group) != 96 or not gen_valid.all():
                reasons.append("missing_or_invalid_generation")
            if not wx_valid.all():
                reasons.append("missing_or_invalid_weather")
            if reasons:
                plant_report["rejected"].append(
                    {
                        "date": str(day.date()),
                        "reasons": reasons,
                        "valid_generation_slots": int(gen_valid.sum()),
                        "valid_weather_slots": int(wx_valid.sum()),
                    }
                )
                report["rejected_days"] += 1
                continue
            hourly = (
                pd.DataFrame(
                    {
                        WEATHER_COLUMNS[0]: group.IRRADIATION * 1000,
                        WEATHER_COLUMNS[1]: group.AMBIENT_TEMPERATURE,
                    }
                )
                .resample("h")
                .mean()
            )
            features = build_daily_features(hourly, plant_id).iloc[0].to_dict()
            records.append(
                {
                    "date": str(day.date()),
                    "day_start_utc": day.tz_convert("UTC").isoformat(),
                    **features,
                    "energy_kwh": float(group.power_kw.sum() * 0.25),
                }
            )
            plant_report["accepted_days"] += 1
            report["accepted_days"] += 1
        report["plants"][str(plant_id)] = plant_report
        for path in (gen_path, wx_path):
            report["sources"][path.name] = sha256(path)
    if not records:
        raise ValueError(
            "No complete measured days available; refusing to invent daily labels"
        )
    data = (
        pd.DataFrame(records).sort_values(["date", "plant_id"]).reset_index(drop=True)
    )
    data["plant_id"] = data.plant_id.astype(int)
    return data, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, required=True, help="Raw Kaggle directory or data/raw"
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="Output directory or .csv path"
    )
    args = parser.parse_args()
    data, report = build_daily_dataset(args.input)
    path = (
        args.output
        if args.output.suffix == ".csv"
        else args.output / "daily_kaggle.csv"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(path, index=False)
    report["dataset_sha256"] = sha256(path)
    write_json(path.with_name("daily_quality_report.json"), report)
    print(
        f"Daily labels: {len(data)} accepted, {report['rejected_days']} rejected -> {path}"
    )


if __name__ == "__main__":
    main()
