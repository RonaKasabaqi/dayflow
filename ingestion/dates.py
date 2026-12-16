from datetime import date, timedelta


def month_ranges(start: date, end: date) -> list[tuple[date, date]]:
    """Split [start, end] into (first_day, last_day) chunks, one per calendar month."""
    ranges = []
    current = start
    while current <= end:
        if current.month == 12:
            next_month = date(current.year + 1, 1, 1)
        else:
            next_month = date(current.year, current.month + 1, 1)
        month_end = min(next_month - timedelta(days=1), end)
        ranges.append((current, month_end))
        current = next_month
    return ranges
