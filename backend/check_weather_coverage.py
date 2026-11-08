"""Check live Open-Meteo coverage for the 77 configured Thai province coordinates.

Run from repo root: PYTHONPATH=backend python backend/check_weather_coverage.py
This is an operational check; unit tests use deterministic weather fixtures.
"""

import asyncio
import json
from pathlib import Path

import httpx

from app.services.weather import WeatherServiceError, fetch_hourly_forecast


async def main() -> int:
    locations = json.loads((Path(__file__).parent / "app/data/locations_th.json").read_text(encoding="utf-8"))
    semaphore = asyncio.Semaphore(4)
    async with httpx.AsyncClient(timeout=20) as client:
        async def check(location):
            async with semaphore:
                try:
                    payload = await fetch_hourly_forecast(
                        location["latitude"], location["longitude"], 1, client=client
                    )
                    hourly = payload["hourly"]
                    count = len(hourly["time"])
                    return {"province_code": location["province_code"], "hours": count,
                            "ok": count > 0 and all(len(values) == count and all(value is not None for value in values)
                                                    for values in hourly.values())}
                except (WeatherServiceError, KeyError, TypeError) as exc:
                    return {"province_code": location["province_code"], "ok": False, "error": str(exc)}

        results = await asyncio.gather(*(check(location) for location in locations))
    report = {"checked": len(results), "passed": sum(row["ok"] for row in results),
              "failed": [row for row in results if not row["ok"]]}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] == 77 else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
