"""Pure functions that turn bronze responses into silver rows. No database access here."""

import pandas as pd

# Values outside these limits are impossible and become NULL in silver (ADR 0005).
# Same limits as the CHECK constraints in infra/postgres/init/03_silver.sql.
# None means no limit on that side.
IMPOSSIBLE_LIMITS = {
    "pm10": (0, None),
    "pm2_5": (0, None),
    "nitrogen_dioxide": (0, None),
    "european_aqi": (0, None),
    "wind_speed_10m": (0, None),
    "relative_humidity_2m": (0, 100),
    "temperature_2m": (-60, 60),
}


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


def null_impossible(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Set values outside IMPOSSIBLE_LIMITS to NULL (ADR 0005).
    Returns the cleaned DataFrame and one issue per replaced value.
    Missing values are not issues: NaN compared with a limit is always False."""
    df = df.copy()
    issues = []
    for column, (low, high) in IMPOSSIBLE_LIMITS.items():
        if column not in df.columns:
            continue
        values = df[column].astype("float64")
        bad = pd.Series(False, index=df.index)
        if low is not None:
            bad |= values < low
        if high is not None:
            bad |= values > high
        for _, row in df[bad].iterrows():
            issues.append({
                "city": row["city"],
                "time_utc": row["time_utc"],
                "column": column,
                "value": row[column],
                "bronze_id": row["bronze_id"],
            })
        df[column] = values.mask(bad)
    return df, issues
