# DayFlow – Daily Life Intelligence Platform

A data platform that brings everyday information for Kosovo into one place.
First module: **AirPulse** – hourly air quality and weather for Prishtina, Prizren and Peja.

## Problem

In winter, Kosovo's cities, Prishtina above all, regularly have some of the worst air quality in Europe.
Coal-fired power plants, household heating with wood and coal, and traffic all contribute, and the
smog affects everyone's health. The data that exists is scattered across different websites, rarely
kept as history, and hard to compare between cities. DayFlow collects it in one place, stores the full
history, and makes it possible to answer simple questions such as "how much worse is the air in winter?"

## Architecture

```
Open-Meteo APIs ──► ingestion/ (Python) ──► bronze ──► silver ──► gold ──► API / dashboard
                    httpx, retry,          raw JSON   (Sprint 2) (dbt)
                    idempotent writes      PostgreSQL
```

Data flows through a medallion architecture (see `docs/decisions/0001-medallion-architecture.md`):

- **bronze**: raw API responses exactly as received, one row per request, deduplicated by a payload hash
- **silver**: cleaned, validated, one row per city and hour in UTC (next sprint)
- **gold**: analytics models for dashboards and the API (later)

## First result

Monthly mean PM10 for Prishtina, Prizren and Peja over two years, computed from the bronze layer.

![Monthly mean PM10](docs/img/pm10_monthly.png)

Data: [Open-Meteo.com](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)),
based on the Copernicus Atmosphere Monitoring Service (CAMS). Changed: hourly values aggregated to monthly means.

- PM10 is far higher in winter than in summer. In Prishtina the monthly mean is roughly 10-13 µg/m³
  in May-August and rises to about 40 (winter 2024/25) and about 55 (December 2025).
- Prishtina and Prizren follow each other closely; Peja is consistently lower. The reason is not yet
  known and may be a modelling effect, so it will be checked against station data (Sprint 5).
- These are model values (Open-Meteo forecasts and reanalysis), not station measurements, and monthly
  means hide short, severe episodes.

The chart is produced by `analysis/export_pm10.sql` and `analysis/plot_pm10_history.py`.

## Quick start

Requirements: Docker Desktop, Python 3.13, Git Bash (on Windows).

```bash
# 1. Configuration: copy the example and set your own password
cp .env.example .env

# 2. Start PostgreSQL (schemas and the bronze table are created on first start)
docker compose up -d

# 3. Python environment
python -m venv .venv
source .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

PostgreSQL is published on port **5433**, so it does not clash with a local PostgreSQL on 5432.

## Usage

```bash
# Latest forecast for one city, or for all cities
python -m ingestion --city prishtina
python -m ingestion --city all

# Backfill history, fetched in monthly chunks
python -m ingestion --city all --start 2024-12-01 --end 2026-11-30
```

Running a command twice is safe: responses that are already stored are skipped, not duplicated.
If one city or month fails, the others still run and the command exits with an error code.

## Tests

```bash
python -m pytest -v
```

The tests need no network and no database: HTTP calls are replaced by fakes.

## Project structure

```
ingestion/          Open-Meteo client, bronze writer and CLI
  cities.yaml       the cities and their coordinates
  config.py         city and database settings
  client.py         HTTP requests with timeout and retry with backoff
  bronze.py         payload hash and idempotent insert
  dates.py          splits a date range into monthly chunks
  __main__.py       command-line interface
infra/postgres/     database init scripts (schemas, bronze table)
tests/              pytest tests
docs/               source inventory, decisions (ADRs), journal
```

## Data sources

| Source | Used for | Based on | License |
| --- | --- | --- | --- |
| [Open-Meteo](https://open-meteo.com) Forecast API | weather forecast | national weather services | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [Open-Meteo](https://open-meteo.com) Historical Weather API | temperature, humidity, wind (history) | ERA5, ERA5-Land, ECMWF IFS | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [Open-Meteo](https://open-meteo.com) Air Quality API | PM2.5, PM10, NO₂, European AQI | CAMS European and global models | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

Weather data by [Open-Meteo.com](https://open-meteo.com/).
Air quality: CAMS European air quality forecasts, ENSEMBLE data, Copernicus Atmosphere Monitoring Service (CAMS).
Historical weather: generated using Copernicus Climate Change Service information.

The values are model data (forecasts and reanalysis), not measurements from ground stations.
DayFlow transforms the data (silver) and aggregates it (gold, charts); the raw responses are kept unchanged in bronze.
The free Open-Meteo API is for non-commercial use only; DayFlow is a non-commercial learning project.

## Status

- **Sprint 0 (done):** project structure, PostgreSQL in Docker, medallion schemas
- **Sprint 1 (done):** ingestion of forecasts and two years of history for three cities into bronze,
  with retry, idempotent writes and tests
- **Next, Sprint 2:** silver layer with Pandas: one row per city and hour, timestamps in UTC, validation

Later: dbt models (gold), orchestration with Airflow or Dagster, more sources (OpenAQ, Sensor.Community,
the official Kosovo air quality portal), FastAPI and a Grafana dashboard.

## License

See [LICENSE](LICENSE).
