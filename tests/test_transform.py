import pandas as pd
import pytest

from processing.transform import add_time_utc, hourly_frame


def make_response(hourly: dict) -> dict:
    """A tiny hand-made bronze response."""
    return {"utc_offset_seconds": 3600, "hourly": hourly}


THREE_HOURS = {
    "time": ["2025-01-01T00:00", "2025-01-01T01:00", "2025-01-01T02:00"],
    "pm10": [61.0, None, 58.9],
}


def test_hourly_frame_one_row_per_hour():
    df = hourly_frame(make_response(THREE_HOURS))
    assert len(df) == 3
    assert list(df["time_local"].dt.hour) == [0, 1, 2]


def test_hourly_frame_parses_time():
    df = hourly_frame(make_response(THREE_HOURS))
    assert "time" not in df.columns
    assert pd.api.types.is_datetime64_any_dtype(df["time_local"])


def test_hourly_frame_keeps_missing_values():
    df = hourly_frame(make_response(THREE_HOURS))
    assert pd.isna(df["pm10"][1])
    assert df["pm10"][2] == 58.9


def test_hourly_frame_rejects_lists_of_different_length():
    response = make_response({
        "time": ["2025-01-01T00:00", "2025-01-01T01:00"],
        "pm10": [61.0],
    })
    with pytest.raises(ValueError, match="differ in length"):
        hourly_frame(response)


def test_add_time_utc_summer_uses_response_offset():
    # Evidence from B2: bronze 2025-07-01T00:00 (offset 3600) matched UTC 2025-06-30 23:00.
    df = hourly_frame(make_response({"time": ["2025-07-01T00:00"], "pm10": [8.6]}))
    df = add_time_utc(df, 3600)
    assert df["time_utc"][0] == pd.Timestamp("2025-06-30 23:00", tz="UTC")


def test_add_time_utc_handles_dst_hours():
    # 2025-03-30T02:00 does not exist in Belgrade, 2025-10-26T02:00 happens twice there.
    # With the fixed offset both are ordinary hours and must not crash.
    df = hourly_frame(make_response({"time": ["2025-03-30T02:00", "2025-10-26T02:00"], "pm10": [1.0, 2.0]}))
    df = add_time_utc(df, 3600)
    assert list(df["time_utc"]) == [
        pd.Timestamp("2025-03-30 01:00", tz="UTC"),
        pd.Timestamp("2025-10-26 01:00", tz="UTC"),
    ]


def test_add_time_utc_offset_zero_keeps_time():
    # New requests use timezone=UTC, so the offset is 0 and the clock time stays the same.
    df = hourly_frame(make_response({"time": ["2026-12-24T12:00"], "pm10": [5.0]}))
    df = add_time_utc(df, 0)
    assert df["time_utc"][0] == pd.Timestamp("2026-12-24 12:00", tz="UTC")


def test_add_time_utc_does_not_change_input():
    df = hourly_frame(make_response(THREE_HOURS))
    add_time_utc(df, 3600)
    assert "time_utc" not in df.columns
