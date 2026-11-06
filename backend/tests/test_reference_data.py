"""Reference data must be complete and must not be presented as solar labels."""

import json
from pathlib import Path

from app.api.routes import get_egat_capacity


def test_locations_cover_all_77_unique_provinces() -> None:
    path = Path(__file__).resolve().parents[1] / "app/data/locations_th.json"
    locations = json.loads(path.read_text(encoding="utf-8"))
    assert len(locations) == 77
    assert len({row["province_code"] for row in locations}) == 77
    assert all(5 <= row["latitude"] <= 21 and 97 <= row["longitude"] <= 106 for row in locations)


def test_egat_reference_is_national_context() -> None:
    response = get_egat_capacity()
    assert response["source"] == "EGAT"
    assert response["solar_only"] is False
    assert response["used_for_prediction"] is False
    assert response["annual"][-1]["year_be"] == 2568
    assert response["annual"][-1]["total_mw"] == 49962.11
