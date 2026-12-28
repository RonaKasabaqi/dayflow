import pandas as pd
import pytest

from processing.transform import add_time_utc, hourly_frame, keep_latest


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


def make_rows(rows: list[tuple]) -> pd.DataFrame:
    """Rows of (city, time_utc, pm10, bronze_id, ingested_at)."""
    df = pd.DataFrame(rows, columns=["city", "time_utc", "pm10", "bronze_id", "ingested_at"])
    df["time_utc"] = pd.to_datetime(df["time_utc"], utc=True)
    df["ingested_at"] = pd.to_datetime(df["ingested_at"], utc=True)
    return df


OLDER = ("prishtina", "2025-01-01 00:00", 45.2, 16, "2026-12-16 14:00")
NEWER = ("prishtina", "2025-01-01 00:00", 46.1, 250, "2027-02-01 09:00")


def test_keep_latest_newer_ingestion_wins():
    result = keep_latest(make_rows([OLDER, NEWER]))
    assert len(result) == 1
    assert result["pm10"][0] == 46.1


def test_keep_latest_does_not_depend_on_input_order():
    result = keep_latest(make_rows([NEWER, OLDER]))
    assert len(result) == 1
    assert result["pm10"][0] == 46.1


def test_keep_latest_keeps_different_cities_and_hours():
    result = keep_latest(make_rows([
        ("prishtina", "2025-01-01 01:00", 47.8, 16, "2026-12-16 14:00"),
        ("peja", "2025-01-01 00:00", 30.0, 17, "2026-12-16 14:00"),
        ("prishtina", "2025-01-01 00:00", 45.2, 16, "2026-12-16 14:00"),
    ]))
    assert len(result) == 3
    assert list(result["city"]) == ["peja", "prishtina", "prishtina"]
    assert list(result["time_utc"].dt.hour) == [0, 0, 1]


def test_keep_latest_same_ingested_at_uses_bronze_id():
    result = keep_latest(make_rows([
        ("prishtina", "2025-01-01 00:00", 9.0, 9, "2026-12-16 14:00"),
        ("prishtina", "2025-01-01 00:00", 5.0, 5, "2026-12-16 14:00"),
    ]))
    assert len(result) == 1
    assert result["bronze_id"][0] == 9
