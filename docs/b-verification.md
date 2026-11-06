# B1–B4 verification / TDD evidence

> บันทึกการตรวจเดิมก่อนเพิ่ม 77 จังหวัดและข้อมูล EGAT; ไม่ใช่หลักฐานว่าโมเดลผ่านการทดสอบกับผลผลิตโซลาร์ไทย ดู [งานตรวจรอบถัดไป](next-phase.md)

27 Oct 2026 · branch `rattanapon` · source: `Project-Roles.md` B1–B4 and `Project.md` §19.

## User journeys and guarantees

- Researcher can reproduce measured daily energy labels without treating missing inverters as low production.
- Researcher can select a daily ML model on validation dates and evaluate future dates without using test targets for selection.
- Backend can load a real daily pipeline and call its `predict()` with the same weather feature definitions used in training.
- Reviewer can inspect RF/XGB/baseline metrics, raw predictions, actual-vs-predicted charts and honest Thai-weather limitations.

## RED / GREEN checkpoints

1. Initial RED: `.venv/Scripts/python.exe -m pytest ml/tests -q --tb=line --basetemp=.tmp/pytest-red-2` → **23 failed** due to missing B implementations. Earlier dependency/temp-directory failures were setup problems and are not counted as RED evidence.
2. RED checkpoint **`e22c182`**: tests for complete-day integration, missing/negative/conflicting data, inference parity, chronology, artifact loading and NASA/DEDE parsing.
3. GREEN checkpoint **`708313d`**: same initial suite → **23 passed** after implementation. Preparation on real data → **35 accepted / 33 rejected plant-days**.
4. Added real-data CLI workflow and issuance/units RED tests. `.venv/Scripts/python.exe -m pytest ml/tests/test_daily_forecast.py -q --tb=line --basetemp=.tmp/pytest-forecast-red` → **5 failed** because `predict_daily` was absent. RED checkpoint **`8e61add`**.
5. Implemented real Open-Meteo inference, then same five tests → **5 passed**. Added further failure, isolation and integration checks; final combined run below is GREEN.

All checkpoint commits were created on `rattanapon` and remain in its ancestry; no squashing or merging was performed.

## Final verification

| Phase | Result | Evidence |
|---|---|---|
| Build / import | PASS | `.venv/Scripts/python.exe -m compileall -q ml/scripts ml/tests`; real CLI preparation, training and evaluation ran successfully |
| Types | PASS | `.venv/Scripts/pyright.exe --project ml/pyrightconfig.json` → 0 errors, 0 warnings |
| Lint / format | PASS | Ruff check and format check on the five B scripts and `ml/tests` → all checks passed, 10 files formatted |
| Tests | PASS | **39 passed**, 1 third-party deprecation warning, 11.52 seconds |
| Coverage | PASS | **95.92%** total across five B modules; per-module 94–98% |
| Security review | PASS within changed scope | No embedded credentials, `eval`, `exec`, shell execution or TLS bypass in B scripts; raw data path is local, network URL is fixed Open-Meteo HTTPS with 30s timeout |
| Diff review | PASS | Only B scripts/tests/docs/artifacts, processed B datasets and local-test ignore rules; `git diff --check` clean |
| Real weather smoke | PASS | `predict_daily.py --days 3 --plant-id 4135001` called real Open-Meteo and real daily `predict()`; evidence in `daily_openmeteo_smoke.json` |
| Visual review | PASS | Inspected all three generated PNGs; axes, legends and labels readable, no clipping |
| Branch protection | PASS | `main` and `origin/main` remain `8cf1e11`; A's original hourly artifact/report were not modified |

Final test command from repository root:

```powershell
$env:PYTHONPATH = "$PWD/backend"
& ./.venv/Scripts/python.exe -m pytest ml/tests backend/tests --cov=prepare_daily --cov=train_daily --cov=evaluate_models --cov=validate_thai_weather --cov=predict_daily --cov-report=term-missing --cov-fail-under=80 -q --tb=short --basetemp=.tmp/pytest-b-and-backend
```

This run requires the backend dependencies in addition to `ml/requirements-b.txt` (the existing `backend/requirements.txt` supplies FastAPI/httpx).

| Module | Statements | Covered |
|---|---:|---:|
| `prepare_daily.py` | 124 | 95% |
| `train_daily.py` | 89 | 96% |
| `evaluate_models.py` | 94 | 98% |
| `validate_thai_weather.py` | 81 | 96% |
| `predict_daily.py` | 53 | 94% |

Static checking uses basic mode with `useLibraryCodeForTypes=false`: third-party pandas/sklearn runtime internals lack complete type stubs, so this checks our Python interfaces/control flow without pretending to prove DataFrame schemas statically. Runtime schema/shape/finite-value checks are covered by tests.

## What the tests prove

| Guarantee | Test / evidence |
|---|---|
| Integrate measured 15-minute plant power only | `test_labels_integrate_measured_power_only` |
| Exclude missing slots/inverters, negative/NaN readings, conflicting duplicates and invalid weather | `test_incomplete_or_invalid_days_are_excluded` |
| Identical duplicate readings do not double energy | `test_identical_duplicates_do_not_double_energy` |
| Shared weather preprocessing matches training exactly | `test_training_and_inference_weather_features_match` |
| Partial/duplicate/naive/nonfinite weather and unknown plants fail | `test_forecast_features_reject_bad_input` |
| All plants on a date remain in the same chronological split | `test_date_split_keeps_all_plants_on_same_side` |
| Changing test targets cannot change selected model or its predictions | `test_test_targets_cannot_change_model_selection` |
| Artifact contains real sklearn Pipeline and backend service calls its `predict()` | `test_training_saves_real_pipeline_loadable_by_backend` |
| NASA header/sentinel handling and DEDE unknown units remain explicit | `test_nasa_header_sentinels_and_wh_units`, `test_dede_monthly_profile_keeps_unknown_units_explicit` |
| Whole B1–B4 CLI workflow reproduces real bundled-data outputs in isolation | `test_b1_to_b4_real_data_workflow` |
| Only full future days reach daily model; wrong units/missing values/negative predictions never trigger fallback | `test_only_full_future_days_go_to_model`, `test_invalid_forecast_never_produces_fallback` |
| Missing/corrupt artifact fails before weather IO | `test_missing_corrupt_artifact_fails_before_weather_io` |
| CLI records output from loaded model plus raw weather, input snapshot and hash | `test_fetch_and_cli_record_actual_model_output` (network mocked for repeatability; real network verified separately) |
| Existing backend predict/schema/missing-model and health/location/history scaffold tests still pass | All 6 existing `backend/tests` |

## Limits, follow-ups and review status

- One warning comes from the installed Starlette/httpx compatibility path; tests pass. No test is skipped or disabled.
- Windows sandbox blocks asyncio's local socketpair, causing HTTP TestClient to hang; a faulthandler trace identified that location. The final backend/combined tests were rerun outside the sandbox and passed without changing application code.
- Production entrypoint guards (`if __name__ == '__main__'`) and a few explicit invalid-data branches are outside coverage; all CLI entrypoints were also executed directly with real data.
- Joblib is used only for trusted repository artifacts, not untrusted uploads.
- Synthetic/constant values occur only in isolated test fixtures. Production artifacts and predictions use the bundled measured Kaggle data and trained RF/XGBoost.
- NASA/DEDE checks are descriptive, not paired-site calibration or Thai power validation. DEDE units and station provenance remain unverified and are documented rather than invented.
- The weather training set is observed sensor data, not historical issued forecasts. True day-ahead accuracy, independent unseen-plant performance and Thai generation accuracy remain unproven.
- Full Dashboard/API/DB integration belongs to C/D; this checkout's forecast endpoint remains scaffold. The tests prove service-level `predict()` integration and real weather-to-model inference, not a working forecast HTTP endpoint.
- Independent human cross-review required by `HANDOFF.md` is still pending. No merge or external publication has been performed.
