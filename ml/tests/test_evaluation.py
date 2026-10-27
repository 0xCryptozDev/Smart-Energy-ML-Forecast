import numpy as np
import pandas as pd
import pytest


def test_metrics_handle_zero_and_single_row_without_nan():
    from evaluate_models import regression_metrics

    result = regression_metrics([0.0], [0.0])
    assert result["mae"] == 0
    assert result["r2"] is None
    assert result["nmae_mean"] is None


def test_nasa_header_sentinels_and_wh_units(tmp_path):
    from validate_thai_weather import load_nasa

    path = tmp_path / "nasa.csv"
    path.write_text(
        "-BEGIN HEADER-\nDates in LST\nALLSKY_SFC_SW_DWN (Wh/m^2)\n-END HEADER-\n"
        "YEAR,MO,DY,HR,ALLSKY_SFC_SW_DWN,T2M\n"
        "2023,1,1,0,0,20\n2023,1,1,1,-999,-999\n",
        encoding="utf-8",
    )
    data = load_nasa(path)
    assert data.radiation_wh_m2.iloc[0] == 0
    assert np.isnan(data.radiation_wh_m2.iloc[1])
    assert np.isnan(data.temperature_c.iloc[1])
    assert data.attrs["time_standard"] == "LST"
    path.write_text("YEAR,MO,DY,HR,ALLSKY_SFC_SW_DWN,T2M\n2023,1,1,0,0,20\n")
    with pytest.raises(ValueError):
        load_nasa(path)


def test_error_segments_include_night_and_low_radiation_proxy():
    from evaluate_models import segment_metrics

    frame = pd.DataFrame(
        {
            "timestamp_ist": pd.date_range("2020-06-01", periods=24, freq="h"),
            "shortwave_radiation_wm2": [0.0] * 24,
            "actual": [0.0] * 24,
            "model": [1.0] * 24,
        }
    )
    result = segment_metrics(frame, "model", 100.0)
    assert result["night"]["rows"] == 11
    assert result["night"]["max_prediction"] == 1
    assert result["low_radiation_daylight_proxy"]["rows"] == 13


def test_dede_monthly_profile_keeps_unknown_units_explicit(tmp_path):
    from validate_thai_weather import summarize_dede

    path = tmp_path / "dede.csv"
    row = {"จังหวัด": ["กรุงเทพมหานคร"], "lattitude": [13.75], "Longitude": [100.5]}
    months = [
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
    row.update({m: [float(i + 10)] for i, m in enumerate(months)})
    pd.DataFrame(row).to_csv(path, index=False)
    result = summarize_dede(path)
    assert result["rows"] == 1
    assert result["unit_verified"] is False
    assert len(result["monthly_mean_native"]) == 12
