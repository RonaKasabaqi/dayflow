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
