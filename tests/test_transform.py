import pandas as pd
import pytest

from processing.transform import hourly_frame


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
