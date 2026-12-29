import pandas as pd
import pytest

from processing.transform import (
    add_time_utc,
    flag_suspicious,
    frame_from_bronze,
    hourly_frame,
    keep_latest,
    null_impossible,
)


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


def test_null_impossible_replaces_negative_pm():
    df = make_rows([("prishtina", "2025-01-01 00:00", -3.0, 16, "2026-12-16 14:00")])
    cleaned, issues = null_impossible(df)
    assert pd.isna(cleaned["pm10"][0])
    assert len(issues) == 1
    assert issues[0]["column"] == "pm10"
    assert issues[0]["value"] == -3.0
    assert issues[0]["bronze_id"] == 16


def test_null_impossible_keeps_good_and_missing_values():
    df = make_rows([
        ("prishtina", "2025-01-01 00:00", 45.2, 16, "2026-12-16 14:00"),
        ("prishtina", "2025-01-01 01:00", None, 16, "2026-12-16 14:00"),
    ])
    cleaned, issues = null_impossible(df)
    assert cleaned["pm10"][0] == 45.2
    assert pd.isna(cleaned["pm10"][1])
    assert issues == []


def test_null_impossible_checks_upper_limit_and_only_bad_column():
    df = pd.DataFrame({
        "city": ["prishtina", "prishtina"],
        "time_utc": pd.to_datetime(["2025-07-01 00:00", "2025-07-01 01:00"], utc=True),
        "relative_humidity_2m": [104.0, 80.0],
        "temperature_2m": [25.0, 24.0],
        "bronze_id": [20, 20],
    })
    cleaned, issues = null_impossible(df)
    assert pd.isna(cleaned["relative_humidity_2m"][0])
    assert cleaned["relative_humidity_2m"][1] == 80.0
    assert list(cleaned["temperature_2m"]) == [25.0, 24.0]
    assert [i["column"] for i in issues] == ["relative_humidity_2m"]


def test_null_impossible_limits_are_inclusive():
    df = pd.DataFrame({
        "city": ["peja"] * 3,
        "time_utc": pd.to_datetime(["2025-01-01 00:00", "2025-01-01 01:00", "2025-01-01 02:00"], utc=True),
        "relative_humidity_2m": [0.0, 100.0, 50.0],
        "pm10": [0.0, 1.0, 2.0],
        "bronze_id": [21, 21, 21],
    })
    _, issues = null_impossible(df)
    assert issues == []


def test_null_impossible_works_on_integer_column():
    # The API sends european_aqi as whole numbers, so Pandas reads it as integers.
    df = pd.DataFrame({
        "city": ["peja", "peja"],
        "time_utc": pd.to_datetime(["2025-01-01 00:00", "2025-01-01 01:00"], utc=True),
        "european_aqi": [25, -1],
        "bronze_id": [22, 22],
    })
    cleaned, issues = null_impossible(df)
    assert cleaned["european_aqi"][0] == 25
    assert pd.isna(cleaned["european_aqi"][1])
    assert len(issues) == 1


def test_null_impossible_does_not_change_input():
    df = make_rows([("prishtina", "2025-01-01 00:00", -3.0, 16, "2026-12-16 14:00")])
    null_impossible(df)
    assert df["pm10"][0] == -3.0


def test_flag_suspicious_reports_but_keeps_value():
    df = make_rows([
        ("prishtina", "2025-12-19 22:00", 297.2, 30, "2026-12-18 10:00"),
        ("prishtina", "2025-12-19 23:00", 750.0, 30, "2026-12-18 10:00"),
    ])
    issues = flag_suspicious(df)
    assert [i["value"] for i in issues] == [750.0]
    assert df["pm10"][1] == 750.0


def test_flag_suspicious_checks_low_temperature():
    df = pd.DataFrame({
        "city": ["peja", "peja"],
        "time_utc": pd.to_datetime(["2025-01-10 05:00", "2025-01-10 06:00"], utc=True),
        "temperature_2m": [-11.2, -40.0],
        "bronze_id": [31, 31],
    })
    issues = flag_suspicious(df)
    assert [(i["column"], i["value"]) for i in issues] == [("temperature_2m", -40.0)]


def test_suspicious_limits_are_inside_impossible_limits():
    # A suspicious limit outside the impossible range could never fire.
    from processing.transform import IMPOSSIBLE_LIMITS, SUSPICIOUS_LIMITS
    for column, (low, high) in SUSPICIOUS_LIMITS.items():
        impossible_low, impossible_high = IMPOSSIBLE_LIMITS[column]
        if low is not None and impossible_low is not None:
            assert low > impossible_low, column
        if high is not None and impossible_high is not None:
            assert high < impossible_high, column


def bronze_row(bronze_id, city, ingested_at, offset, times, pm10):
    response = {"utc_offset_seconds": offset, "hourly": {"time": times, "pm10": pm10}}
    return (bronze_id, city, pd.Timestamp(ingested_at, tz="UTC"), response)


def test_frame_from_bronze_combines_rows_and_converts_time():
    rows = [
        bronze_row(1, "prishtina", "2026-12-16 14:00", 3600, ["2025-01-01T00:00", "2025-01-01T01:00"], [45.2, 47.8]),
        bronze_row(2, "peja", "2026-12-16 14:00", 3600, ["2025-01-01T00:00"], [30.0]),
    ]
    df = frame_from_bronze(rows)
    assert len(df) == 3
    assert list(df["city"]) == ["peja", "prishtina", "prishtina"]
    assert df["time_utc"][0] == pd.Timestamp("2024-12-31 23:00", tz="UTC")
    assert list(df["bronze_id"]) == [2, 1, 1]


def test_frame_from_bronze_old_and_new_offsets_meet_in_utc():
    # Old rows use offset 3600, new UTC rows use 0. The same UTC hour must collapse to one row,
    # and the newer response wins.
    rows = [
        bronze_row(10, "prishtina", "2026-12-16 14:00", 3600, ["2025-01-01T00:00"], [45.2]),
        bronze_row(20, "prishtina", "2027-02-01 09:00", 0, ["2024-12-31T23:00"], [46.1]),
    ]
    df = frame_from_bronze(rows)
    assert len(df) == 1
    assert df["pm10"][0] == 46.1
    assert df["bronze_id"][0] == 20


def test_frame_from_bronze_empty():
    assert len(frame_from_bronze([])) == 0
