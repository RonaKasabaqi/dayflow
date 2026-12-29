import pandas as pd

from processing.silver import AIR_COLUMNS, WEATHER_COLUMNS, to_db_rows


def test_to_db_rows_turns_nan_into_none():
    df = pd.DataFrame({"city": ["prishtina"], "pm10": [float("nan")], "pm2_5": [11.5]})
    rows = to_db_rows(df, ["city", "pm10", "pm2_5"])
    assert rows == [("prishtina", None, 11.5)]


def test_to_db_rows_keeps_requested_column_order():
    df = pd.DataFrame({"pm2_5": [11.5], "city": ["peja"], "pm10": [14.2]})
    rows = to_db_rows(df, ["city", "pm10", "pm2_5"])
    assert rows == [("peja", 14.2, 11.5)]


def test_to_db_rows_keeps_timestamps_and_ids():
    time_utc = pd.Timestamp("2025-01-01 00:00", tz="UTC")
    df = pd.DataFrame({"city": ["peja"], "time_utc": [time_utc], "bronze_id": [16]})
    rows = to_db_rows(df, ["city", "time_utc", "bronze_id"])
    assert rows == [("peja", time_utc, 16)]


def test_columns_match_silver_tables():
    # Must match infra/postgres/init/03_silver.sql.
    assert AIR_COLUMNS == ["pm10", "pm2_5", "nitrogen_dioxide", "european_aqi"]
    assert WEATHER_COLUMNS == ["temperature_2m", "relative_humidity_2m", "wind_speed_10m"]
