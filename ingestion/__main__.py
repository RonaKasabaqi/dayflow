"""CLI.
Forecast:  python -m ingestion --city prishtina
Backfill:  python -m ingestion --city all --start 2024-12-01 --end 2026-11-30
"""

import argparse
import logging
import time
from datetime import date

import psycopg

from ingestion.bronze import save_raw
from ingestion.client import (
    AIR_QUALITY_HOURLY,
    AIR_QUALITY_URL,
    WEATHER_ARCHIVE_URL,
    WEATHER_HOURLY,
    WEATHER_URL,
    build_params,
    fetch_with_retry,
)
from ingestion.config import City, DbSettings, get_city, load_cities
from ingestion.dates import month_ranges

logger = logging.getLogger(__name__)

# (source name stored in bronze, URL, hourly variables)
FORECAST_SOURCES = [
    ("open-meteo-weather", WEATHER_URL, WEATHER_HOURLY),
    ("open-meteo-air", AIR_QUALITY_URL, AIR_QUALITY_HOURLY),
]
HISTORY_SOURCES = [
    ("open-meteo-weather-archive", WEATHER_ARCHIVE_URL, WEATHER_HOURLY),
    ("open-meteo-air-history", AIR_QUALITY_URL, AIR_QUALITY_HOURLY),
]
PAUSE_BETWEEN_CHUNKS = 0.5  # seconds; be polite to a free API


def ingest(conn, city: City, sources, start: date | None, end: date | None) -> None:
    """Fetch every source for one city (and one date range) and save to bronze."""
    for source, url, hourly in sources:
        response = fetch_with_retry(url, build_params(city, hourly, start, end))
        row_id = save_raw(conn, source, city, response)
        period = f" {start}..{end}" if start else ""
        if row_id is None:
            logger.info("%s %s%s: skipped, duplicate", source, city.key, period)
        else:
            logger.info("%s %s%s: saved (id=%s)", source, city.key, period, row_id)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    parser = argparse.ArgumentParser(prog="ingestion")
    parser.add_argument("--city", required=True, help="city key, e.g. prishtina, or 'all'")
    parser.add_argument("--start", type=date.fromisoformat, help="backfill start date, YYYY-MM-DD")
    parser.add_argument("--end", type=date.fromisoformat, help="backfill end date, YYYY-MM-DD")
    args = parser.parse_args()

    if (args.start is None) != (args.end is None):
        parser.error("--start and --end must be used together")
    if args.start and args.start > args.end:
        parser.error("--start must be on or before --end")

    if args.city.lower() == "all":
        cities = list(load_cities().values())
    else:
        try:
            cities = [get_city(args.city)]
        except ValueError as e:
            parser.error(str(e))

    if args.start:
        sources = HISTORY_SOURCES
        chunks = month_ranges(args.start, args.end)
    else:
        sources = FORECAST_SOURCES
        chunks = [(None, None)]  # one "chunk" with no dates = the forecast

    failed = []
    with psycopg.connect(DbSettings.from_env().conninfo()) as conn:
        for city in cities:
            for start, end in chunks:
                try:
                    with conn.transaction():
                        ingest(conn, city, sources, start, end)
                except Exception:
                    logger.exception("%s %s..%s: failed, continuing", city.key, start, end)
                    failed.append(f"{city.key} {start or 'forecast'}")
                if args.start:
                    time.sleep(PAUSE_BETWEEN_CHUNKS)

    if failed:
        raise SystemExit(f"Failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
