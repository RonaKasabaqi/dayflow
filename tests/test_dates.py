from datetime import date

from ingestion.dates import month_ranges


def test_partial_first_and_last_month():
    result = month_ranges(date(2024, 12, 15), date(2025, 2, 10))
    assert result == [
        (date(2024, 12, 15), date(2024, 12, 31)),
        (date(2025, 1, 1), date(2025, 1, 31)),
        (date(2025, 2, 1), date(2025, 2, 10)),
    ]


def test_two_years_gives_24_months():
    assert len(month_ranges(date(2024, 12, 1), date(2026, 11, 30))) == 24


def test_leap_year_february_ends_on_29th():
    assert month_ranges(date(2024, 2, 1), date(2024, 2, 29)) == [(date(2024, 2, 1), date(2024, 2, 29))]