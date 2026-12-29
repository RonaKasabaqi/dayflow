"""CLI: python -m processing --city all

Builds the silver tables from the history rows in bronze (ADR 0004, ADR 0005).
"""

import argparse
import logging

import psycopg

from ingestion.config import DbSettings, get_city, load_cities
from processing.silver import AIR_COLUMNS, WEATHER_COLUMNS, upsert
from processing.transform import flag_suspicious, frame_from_bronze, null_impossible

logger = logging.getLogger(__name__)

# silver table -> (bronze source it is built from, value columns)
TABLES = {
    "air_quality_hourly": ("open-meteo-air-history", AIR_COLUMNS),
    "weather_hourly": ("open-meteo-weather-archive", WEATHER_COLUMNS),
}

BRONZE_SQL = """
    SELECT id, city, ingested_at, response
    FROM bronze.raw_api_responses
    WHERE source = %s AND city = ANY(%s)
"""


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    parser = argparse.ArgumentParser(prog="processing")
    parser.add_argument("--city", required=True, help="city key, e.g. prishtina, or 'all'")
    args = parser.parse_args()

    if args.city.lower() == "all":
        cities = list(load_cities())
    else:
        try:
            cities = [get_city(args.city).key]
        except ValueError as e:
            parser.error(str(e))

    with psycopg.connect(DbSettings.from_env().conninfo()) as conn:
        for table, (source, columns) in TABLES.items():
            with conn.transaction():
                rows = conn.execute(BRONZE_SQL, (source, cities)).fetchall()
                if not rows:
                    logger.warning("%s: no bronze rows for source %s", table, source)
                    continue
                df = frame_from_bronze(rows)
                df, impossible = null_impossible(df)
                for issue in impossible:
                    logger.warning("%s: impossible value set to NULL: %s", table, issue)
                for issue in flag_suspicious(df):
                    logger.warning("%s: suspicious value kept: %s", table, issue)
                changed = upsert(conn, table, columns, df)
                logger.info(
                    "%s: %d hours from %d bronze rows, %d changed, %d impossible",
                    table, len(df), len(rows), changed, len(impossible),
                )


if __name__ == "__main__":
    main()
