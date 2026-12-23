# Journal

Short notes on what happened, what went wrong and what I learned. Newest entries at the bottom.

## 2026-12-06 – Sprint 0: setup

- Project structure, license, README. PostgreSQL (PostGIS image) in Docker Compose with bronze, silver and gold schemas.
- Saved sample Open-Meteo responses (weather and air quality) for the three cities in `data/samples/`.
- Findings from the samples:
  - hourly data comes as parallel lists (one list of times, one list per variable), not as rows
  - times are local (Europe/Belgrade) and have no timezone
  - the returned latitude and longitude are rounded to the model grid, not the coordinates we sent
  - the values are model forecasts, not station measurements
- KOSAVA could not be verified as a source. OpenAQ, Sensor.Community and the Kosovo portal are still to check.

## 2026-12-08 – Sprint 1, day 2: bronze table and config

- Confirmed that `bronze.raw_api_responses` exists in the container, with the unique constraint on
  `(source, city, payload_hash)`.
- Learned: scripts in `docker-entrypoint-initdb.d` only run when the data volume is empty. A schema change
  later needs a migration or `docker compose down -v` (which deletes the data).
- Pinned the five dependencies in `requirements.txt`, listing only the packages we import, not all 18 from `pip freeze`.
- Wrote `cities.yaml` and `config.py`.
- **Problem:** Python could not log in to the database ("password authentication failed"), although
  the password was right.
  - **Cause:** a PostgreSQL installed directly on Windows was also listening on port 5432 and answered first.
    My check inside the container had worked, because it never went through that port.
  - **Fix:** Docker's PostgreSQL now uses port 5433 (`POSTGRES_PORT` in `.env` and `.env.example`).
  - **Lesson:** "authentication failed" does not always mean a wrong password. Check who is listening on the port
    (`netstat -ano`).
- First `cities.yaml` had `...` as coordinates. YAML reads that as text, not an error, so `City` now
  validates latitude and longitude when it is created.

## 2026-12-11 – HTTP client

- `build_params`, `fetch` (10 s timeout, `raise_for_status`) and `fetch_with_retry`.
- Retry rule: retry timeouts, connection errors, 429 and 5xx with backoff of 1 s, 2 s; never retry 400 or 404,
  because the same wrong request fails again.
- **Problem:** the first version of the retry loop had `pass` in each `except` block. If every attempt failed,
  the function returned `None` with no error.
  - **Lesson:** a function must either return a value or raise. Silent `None` is the worst bug in a pipeline.
- Learned: in Python `...` is a real object (`Ellipsis`). `[...]` is not an empty list, and a call like
  `fetch_with_retry(...)` passes one argument.

## 2026-12-14 – Saving to bronze

- `payload_hash` (SHA-256 of the JSON with sorted keys) and `save_raw` with `ON CONFLICT DO NOTHING RETURNING id`.
- `generationtime_ms` changes on every call, so it is left out of the hash. Otherwise every call would get a new
  hash and duplicates would never be found. Two real calls one after the other confirmed this: values 1.05 and 0.53.
- **Problem:** the first check of `payload_hash` printed `True` for "must be equal" while the function still
  returned `None`, because `None == None`.
  - **Lesson:** a test also needs a check that must fail when the code is broken (here: different data must
    give a different hash).
- A file was saved as `brnoze.py`. `ModuleNotFoundError` was about the file name, not the code.

## 2026-12-16 – CLI, tests and backfill

- `python -m ingestion --city prishtina` and `--city all`. One transaction per city, so one failed city does
  not undo the others. Exit code is non-zero if any city fails.
- First real data in bronze. Ids start at 3, not 1: rows from rolled-back test inserts still use up ids.
  Skipped duplicates use up ids too, so ids have gaps.
- Wrong indentation in `__main__.py` (23 and 24 spaces instead of 12) broke the file.
- Tests: `test_config.py`, `test_bronze.py`, `test_client.py`. The retry tests replace `fetch` and `time.sleep`
  with fakes using `monkeypatch`, so they need no network and do not wait.
- **Problem:** pytest reported all tests as passed while several of them only contained TODO comments.
  - **Lesson:** a test without `assert` always passes. After writing a test, break it on purpose once and
    watch it fail. A stronger check is to break the real code (for example `max_attempts` 3 → 2).
- **Problem:** while adding `WEATHER_ARCHIVE_URL`, the line with `AIR_QUALITY_URL` was replaced instead of
  kept. All 14 tests still passed, but the CLI would have crashed on import.
  - **Lesson:** no test imports `__main__.py`, so this kind of break is invisible to the test suite.
    A smoke test for the CLI is still missing.
- Checked the history APIs before writing code: air quality and the weather archive both go back more than
  ten years, and two years fit in one request.
- Backfill in monthly chunks (`dates.py`): 3 cities × 24 months × 2 sources = 144 requests.
  Result: 72 rows per history source and 52,560 hours each (3 cities × 17,520 hours), so nothing is missing.
  All of it is about 1.3 MB in PostgreSQL.
- Typed `git push"` with a stray quote: the shell waited for the closing quote (`>` prompt). Ctrl+C and retry.

## 2026-12-18 – Docs and first result

- README with quick start, usage, project structure, data sources and the CC BY 4.0 attribution for Open-Meteo.
- First chart: monthly mean PM10 over two years. Winter is far worse than summer. Prishtina and Prizren
  are close; Peja is consistently lower, reason not yet known (possibly a model effect, to check against
  station data).
- ADRs 0001 (medallion), 0002 (httpx, psycopg, own retry), 0003 (idempotent bronze, monthly chunks).

## 2026-12-18 – Sprint 2 planned, warm-up done

- Plan for Sprint 2 (silver) in `docs/sprints/sprint-2.md`.
- A1: smoke test `tests/test_cli.py` runs `python -m ingestion --help`. Checked by renaming `AIR_QUALITY_URL`:
  only the smoke test failed, the other 14 tests still passed. This closes the gap from 2026-12-16.
  - **Lesson:** after breaking code on purpose, undo it with `git restore <file>`, not by hand.
    Fixing it by hand left two spaces before `=`, which Git counted as a change.
- A2: checked Open-Meteo's terms. CC BY 4.0; free API is non-commercial only; 600/min, 5,000/h, 10,000/day.
  Air quality data comes from CAMS and needs its own credit, not only Open-Meteo. Historical weather is ERA5
  (Copernicus Climate Change Service). README and source inventory updated.
- A3: `pandas==3.1.2` added.

## 2026-12-23 – Looking inside bronze, and a timezone surprise

- B1: first JSONB queries in `psql` (`->`, `->>`, `jsonb_object_keys`, `jsonb_array_length`).
  - `hourly` holds `time` plus four lists: `pm10`, `pm2_5`, `nitrogen_dioxide`, `european_aqi`.
  - JSONB does not keep key order. That is fine, values are always looked up by name.
  - All lists in all 75 air rows have the same length, so values can be paired by position.
    Silver will still check this, in case a future response is broken.
  - No `null` values in the history: 0 of 52,560 for each of the 7 variables (air and weather).
    The 2013 test request earlier had one missing value, so silver must still handle `null`.
  - Times look like `2025-01-01T00:00`: no `Z`, no `+01:00`. They are "naive" (no timezone).
- B2: expected `utc_offset_seconds` to be 3600 in January and 7200 in July (summer time).
  **It is 3600 for every month.** Three checks:
  1. March 2025 and October 2025 both have 744 hours. Real Belgrade local time would have 743 and 745.
  2. 2025-03-30T02:00 exists in the data, although that hour does not exist in Belgrade (clocks jump to 03:00).
     2025-10-26T02:00 appears only once, although in Belgrade it happens twice.
  3. Fetched the same July day with `timezone=UTC` and compared PM10 hour by hour:
     24 of 24 values match with a 1-hour shift, only 3 of 24 with a 2-hour shift.
  - **Conclusion:** the times are not Belgrade wall-clock time. They are UTC plus a fixed offset for the
    whole response, and that offset is in `utc_offset_seconds`.
  - **Rule for silver:** `time_utc = time_local - utc_offset_seconds`, using each row's own offset.
  - **What would have gone wrong:** `tz_localize("Europe/Belgrade")` would shift every summer hour by one
    hour without any error, and fail on 2025-03-30T02:00 and 2025-10-26T02:00.
  - **Lesson:** investigate the data before writing the transformation. A field we never used in Sprint 1
    (`utc_offset_seconds`) turned out to be the key, and it was only available because bronze keeps the
    full raw response.

## Open points

- Silver must decide which row wins when the same month is stored twice with revised values (see ADR 0003).
- Decide (C1): keep requesting `timezone=Europe/Belgrade`, or switch new requests to `timezone=UTC`.
  Either way, silver must handle the existing rows with the offset rule.
- The timezone rule and its evidence belong in ADR 0004.
