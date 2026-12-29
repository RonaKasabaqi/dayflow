"""Write transformed rows to the silver tables."""

import math

import pandas as pd
import psycopg
from psycopg import sql

# Which columns each silver table gets from the transformed DataFrame (besides city, time_utc, bronze_id).
AIR_COLUMNS = ["pm10", "pm2_5", "nitrogen_dioxide", "european_aqi"]
WEATHER_COLUMNS = ["temperature_2m", "relative_humidity_2m", "wind_speed_10m"]


def to_db_rows(df: pd.DataFrame, columns: list[str]) -> list[tuple]:
    """Rows as tuples in the given column order, ready for psycopg.
    NaN becomes None, so PostgreSQL stores NULL and not the number NaN
    (NaN would even pass CHECK (x >= 0), because PostgreSQL sorts NaN above every number)."""
    rows = []
    for record in df[columns].itertuples(index=False):
        rows.append(tuple(None if isinstance(v, float) and math.isnan(v) else v for v in record))
    return rows


def upsert(conn: psycopg.Connection, table: str, value_columns: list[str], df: pd.DataFrame) -> int:
    """Insert or update rows in silver.<table>, keyed by (city, time_utc).
    A row is only updated when one of its values or its bronze_id changed, so running
    the same load twice changes nothing. Returns the number of rows inserted or updated."""
    columns = ["city", "time_utc", *value_columns, "bronze_id"]
    compared = [*value_columns, "bronze_id"]
    target = sql.Identifier("silver", table)
    query = sql.SQL(
        "INSERT INTO {target} ({columns}) VALUES ({placeholders}) "
        "ON CONFLICT (city, time_utc) DO UPDATE SET {updates}, loaded_at = now() "
        "WHERE ({old}) IS DISTINCT FROM ({new})"
    ).format(
        target=target,
        columns=sql.SQL(", ").join(map(sql.Identifier, columns)),
        placeholders=sql.SQL(", ").join(sql.Placeholder() * len(columns)),
        updates=sql.SQL(", ").join(
            sql.SQL("{c} = EXCLUDED.{c}").format(c=sql.Identifier(c)) for c in compared
        ),
        old=sql.SQL(", ").join(sql.SQL("{t}.{c}").format(t=target, c=sql.Identifier(c)) for c in compared),
        new=sql.SQL(", ").join(sql.SQL("EXCLUDED.{c}").format(c=sql.Identifier(c)) for c in compared),
    )
    with conn.cursor() as cur:
        cur.executemany(query, to_db_rows(df, columns))
        return cur.rowcount
