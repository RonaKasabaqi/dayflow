"""CLI: python -m ingestion --city prishtina"""

import argparse
import logging

import psycopg

from ingestion.bronze import save_raw
from ingestion.client import (
    AIR_QUALITY_HOURLY,
    AIR_QUALITY_URL,
    WEATHER_HOURLY,
    WEATHER_URL,
    build_params,
    fetch_with_retry,
)
from ingestion.config import DbSettings, get_city

logger = logging.getLogger(__name__)

SOURCES = [
    ("open-meteo-weather", WEATHER_URL, WEATHER_HOURLY),
    ("open-meteo-air", AIR_QUALITY_URL, AIR_QUALITY_HOURLY),
]


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    parser = argparse.ArgumentParser(prog="ingestion")
    parser.add_argument("--city", required=True, help="e.g. prishtina")
    args = parser.parse_args()

    city = get_city(args.city)

    with psycopg.connect(DbSettings.from_env().conninfo()) as conn:
        for source, url, hourly in SOURCES:
            response = fetch_with_retry(url, build_params(city, hourly))
            row_id = save_raw(conn, source, city, response)

            if row_id is None:
                logger.info("%s %s: skipped, duplicate", source, city.key)
            else:
                logger.info("%s %s: saved (id=%s)", source, city.key, row_id)


if __name__ == "__main__":
    main()
