"""HTTP client for the Open-Meteo weather and air-quality APIs."""

import logging
import time
from datetime import date

import httpx

from ingestion.config import City

logger = logging.getLogger(__name__)

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WEATHER_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# Same variables as the samples in data/samples/ (2026-12-06).
WEATHER_HOURLY = ["temperature_2m", "relative_humidity_2m", "wind_speed_10m"]
AIR_QUALITY_HOURLY = ["pm10", "pm2_5", "nitrogen_dioxide", "european_aqi"]


def build_params(
    city: City,
    hourly: list[str],
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    """Query parameters for one Open-Meteo request; httpx encodes them into the URL.
    Without dates the API returns its default forecast window."""
    params = {
        "latitude": city.latitude,
        "longitude": city.longitude,
        "hourly": ",".join(hourly),
        "timezone": city.timezone,
    }
    if start_date is not None:
        params["start_date"] = start_date.isoformat()
    if end_date is not None:
        params["end_date"] = end_date.isoformat()
    return params


def fetch(url: str, params: dict, timeout: float = 10.0) -> httpx.Response:
    """Send one GET request. Raises httpx.HTTPStatusError on 4xx/5xx,
    httpx.TimeoutException if the server is too slow."""
    response = httpx.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response


# 429 = rate limited, 5xx = server-side problem: both are usually temporary.
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def fetch_with_retry(url: str, params: dict, max_attempts: int = 3, base_delay: float = 1.0) -> httpx.Response:
    """Call fetch(); on temporary errors wait base_delay * 2^(attempt-1) seconds and try again.
    Permanent errors (e.g. 400, 404) and the last failed attempt are raised to the caller."""
    for attempt in range(1, max_attempts + 1):
        try:
            return fetch(url, params)
        except (httpx.TimeoutException, httpx.ConnectError) as e:
            if attempt == max_attempts:
                raise
            reason = type(e).__name__
        except httpx.HTTPStatusError as e:
            if e.response.status_code not in RETRYABLE_STATUS or attempt == max_attempts:
                raise
            reason = f"HTTP {e.response.status_code}"

        delay = base_delay * 2 ** (attempt - 1)
        logger.warning("Attempt %d/%d failed (%s), retrying in %.1fs", attempt, max_attempts, reason, delay)
        time.sleep(delay)

    raise AssertionError("unreachable")  # the loop always returns or raises
