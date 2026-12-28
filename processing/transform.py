"""Pure functions that turn bronze responses into silver rows. No database access here."""

import pandas as pd


def hourly_frame(response: dict) -> pd.DataFrame:
    """One bronze response -> one row per hour.
    Columns: time_local (naive datetime) and one column per variable."""
    hourly = response["hourly"]

    lengths = {name: len(values) for name, values in hourly.items()}
    if len(set(lengths.values())) != 1:
        raise ValueError(f"hourly lists differ in length: {lengths}")

    df = pd.DataFrame(hourly)
    df = df.rename(columns={"time": "time_local"})
    df["time_local"] = pd.to_datetime(df["time_local"])
    return df


def add_time_utc(df: pd.DataFrame, utc_offset_seconds: int) -> pd.DataFrame:
    """Add a time_utc column: time_local minus the response's own offset, labelled as UTC.
    Open-Meteo times use one fixed offset per response (see ADR 0004), so never
    localize them as Europe/Belgrade."""
    df = df.copy()
    offset = pd.to_timedelta(utc_offset_seconds, unit="s")
    df["time_utc"] = (df["time_local"] - offset).dt.tz_localize("UTC")
    return df


def keep_latest(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (city, time_utc): the row from the most recently ingested bronze
    response wins. bronze_id breaks ties, so the result is the same on every run."""
    df = df.sort_values(["ingested_at", "bronze_id"])
    df = df.drop_duplicates(subset=["city", "time_utc"], keep="last")
    return df.sort_values(["city", "time_utc"]).reset_index(drop=True)
