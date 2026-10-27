"""B4: descriptive Thai weather domain checks, NOT validation of Thai power.

NASA headers explicitly state Wh/m2 per hourly slot and LST (not civil time).
DEDE local CSV has no unit metadata, so preserve native values without inventing
a MJ conversion or treating thousands of administrative locations as 38 stations.
"""

import argparse
from io import StringIO
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from prepare_daily import sha256, write_json

matplotlib.use("Agg")
import matplotlib.pyplot as plt

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
LOCATIONS = {
    "bangkok": (13.7563, 100.5018),
    "chiangmai": (18.7883, 98.9853),
    "nakhonratchasima": (14.9799, 102.0978),
    "phuket": (7.8804, 98.3923),
}


def load_nasa(path: Path) -> pd.DataFrame:
    text = path.read_text(encoding="utf-8-sig")
    if "-END HEADER-" not in text:
        raise ValueError("NASA header is required to verify units and time standard")
    header, csv = text.split("-END HEADER-", 1)
    if "Wh/m^2" not in header or "LST" not in header:
        raise ValueError("Expected NASA hourly Wh/m^2 and LST header")
    frame = pd.read_csv(StringIO(csv.strip()))
    frame["timestamp_lst"] = pd.to_datetime(
        frame[["YEAR", "MO", "DY", "HR"]].rename(
            columns={"YEAR": "year", "MO": "month", "DY": "day", "HR": "hour"}
        )
    )
    frame["radiation_wh_m2"] = pd.to_numeric(
        frame.ALLSKY_SFC_SW_DWN, errors="coerce"
    ).replace(-999, np.nan)
    frame["temperature_c"] = pd.to_numeric(frame.T2M, errors="coerce").replace(
        -999, np.nan
    )
    frame.loc[frame.radiation_wh_m2.lt(0), "radiation_wh_m2"] = np.nan
    if frame.timestamp_lst.duplicated().any():
        raise ValueError("Duplicate NASA hourly timestamps")
    frame.attrs["time_standard"] = "LST"
    return frame


def summarize_dede(path: Path) -> dict:
    frame = pd.read_csv(path)
    values = frame[MONTHS].apply(pd.to_numeric, errors="coerce")
    values = values.where(np.isfinite(values) & values.ge(0))
    means = values.mean()
    return {
        "rows": len(frame),
        "provinces": int(frame["จังหวัด"].nunique()),
        "unit_verified": False,
        "source_year_be": 2560,
        "monthly_mean_native": {m: float(means[m]) for m in MONTHS},
        "monthly_normalized_shape": {m: float(means[m] / means.mean()) for m in MONTHS},
        "invalid_month_cells": int(values.isna().sum().sum()),
        "provenance_caveat": "Local CSV has administrative locations, no sensor IDs or units; catalog title says 38 stations. Do not claim equivalence.",
        "sha256": sha256(path),
    }


def summarize_nasa(
    frame: pd.DataFrame, train_weather: pd.DataFrame
) -> tuple[dict, pd.DataFrame]:
    daily = frame.groupby(frame.timestamp_lst.dt.normalize()).agg(
        slots=("radiation_wh_m2", "size"),
        valid=("radiation_wh_m2", "count"),
        temp_valid=("temperature_c", "count"),
        radiation_wh_m2=("radiation_wh_m2", "sum"),
        temperature_c=("temperature_c", "mean"),
    )
    daily = daily[
        (daily.slots == 24) & (daily.valid == 24) & (daily.temp_valid == 24)
    ].copy()
    daily["radiation_kwh_m2_day"] = daily.radiation_wh_m2 / 1000
    monthly = daily.groupby(daily.index.month)[
        ["radiation_kwh_m2_day", "temperature_c"]
    ].mean()
    valid = frame.dropna(subset=["radiation_wh_m2", "temperature_c"])
    # Numeric Wh/m2 for a one-hour interval equals that interval's mean W/m2.
    rad_low, rad_high = (
        train_weather.shortwave_radiation_wm2.min(),
        train_weather.shortwave_radiation_wm2.max(),
    )
    temp_low, temp_high = (
        train_weather.temperature_2m_c.min(),
        train_weather.temperature_2m_c.max(),
    )
    report = {
        "rows": len(frame),
        "complete_days": len(daily),
        "missing_radiation_rows": int(frame.radiation_wh_m2.isna().sum()),
        "missing_temperature_rows": int(frame.temperature_c.isna().sum()),
        "start_lst": str(frame.timestamp_lst.min()),
        "end_lst": str(frame.timestamp_lst.max()),
        "time_standard": "LST; not Asia/Bangkok, no paired timestamp validation",
        "radiation_hourly_mean_equivalent_wm2": {
            "min": float(valid.radiation_wh_m2.min()),
            "max": float(valid.radiation_wh_m2.max()),
        },
        "temperature_c": {
            "min": float(valid.temperature_c.min()),
            "max": float(valid.temperature_c.max()),
        },
        "fraction_outside_kaggle_train_range": {
            "radiation": float(
                (~valid.radiation_wh_m2.between(rad_low, rad_high)).mean()
            ),
            "temperature": float(
                (~valid.temperature_c.between(temp_low, temp_high)).mean()
            ),
        },
        "monthly": {
            str(i): {k: float(v) for k, v in row.items()}
            for i, row in monthly.to_dict("index").items()
        },
    }
    return report, monthly


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--output", type=Path, default=Path("docs/figures"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    weather = pd.read_csv(args.processed / "hourly_kaggle.csv")
    weather["date"] = pd.to_datetime(weather.timestamp_ist).dt.strftime("%Y-%m-%d")
    from train_daily import time_split

    train_weather, _, _ = time_split(weather[weather.frac_inverters_reporting.ge(1.0)])
    dede_path = args.raw / "dede_irradiance" / "dede_irradiance_stations_2560.csv"
    dede = pd.read_csv(dede_path)
    result = {
        "nasa": {},
        "dede": summarize_dede(dede_path),
        "kaggle_training_range": {
            "radiation_wm2": [
                float(train_weather.shortwave_radiation_wm2.min()),
                float(train_weather.shortwave_radiation_wm2.max()),
            ],
            "temperature_c": [
                float(train_weather.temperature_2m_c.min()),
                float(train_weather.temperature_2m_c.max()),
            ],
        },
        "sources": {
            "nasa": "https://power.larc.nasa.gov/docs/services/api/temporal/hourly/",
            "dede": "https://pei.dede.go.th/dataset/sed01/resource/41ab6cb8-beb9-4262-ad50-ff643b418997",
        },
        "scope": "Weather domain study only; no paired site/year records or Thai AC_POWER ground truth",
    }
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), constrained_layout=True)
    for location, (lat, lon) in LOCATIONS.items():
        path = args.raw / "nasa_power" / f"nasa_power_{location}_2023_2024.csv"
        frame = load_nasa(path)
        summary, monthly = summarize_nasa(frame, train_weather)
        summary["sha256"] = sha256(path)
        # Approximate nearest administrative location; not a matched station.
        distance = (pd.to_numeric(dede.lattitude) - lat) ** 2 + (
            (pd.to_numeric(dede.Longitude) - lon) * np.cos(np.deg2rad(lat))
        ) ** 2
        nearest = dede.loc[distance.idxmin()]
        summary["nearest_dede_administrative_location"] = {
            "province": nearest["จังหวัด"],
            "latitude": float(nearest.lattitude),
            "longitude": float(nearest.Longitude),
            "monthly_native": {m: float(nearest[m]) for m in MONTHS},
        }
        result["nasa"][location] = summary
        axes[0].plot(monthly.index, monthly.radiation_kwh_m2_day, label=location)
        axes[1].plot(
            monthly.index,
            monthly.radiation_kwh_m2_day / monthly.radiation_kwh_m2_day.mean(),
            label=f"NASA {location}",
        )
    axes[1].plot(
        range(1, 13),
        list(result["dede"]["monthly_normalized_shape"].values()),
        "k--",
        label="DEDE all locations (native normalized)",
    )
    axes[0].set(
        title="NASA 2023-2024: monthly mean daily irradiation",
        xlabel="Month",
        ylabel="kWh/m2/day (weather only)",
    )
    axes[1].set(
        title="Seasonal shape; different years/sites, DEDE units unverified",
        xlabel="Month",
        ylabel="Monthly / annual mean",
    )
    for ax in axes:
        ax.set_xticks(range(1, 13))
        ax.legend(fontsize=7)
    fig.savefig(args.output / "thai_weather_domain.png", dpi=170)
    plt.close(fig)
    write_json(args.processed / "thai_weather_validation.json", result)
    print(
        f"B4: {len(result['nasa'])} NASA locations; DEDE {result['dede']['rows']} administrative rows"
    )


if __name__ == "__main__":
    main()
