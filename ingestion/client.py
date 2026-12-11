"""HTTP client for the Open-Meteo weather and air-quality APIs."""

import httpx

from ingestion.config import City

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

# Same variables as the samples in data/samples/ (2026-12-06).
WEATHER_HOURLY = ["temperature_2m", "relative_humidity_2m", "wind_speed_10m"]
AIR_QUALITY_HOURLY = ["pm10", "pm2_5", "nitrogen_dioxide", "european_aqi"]


def build_params(city: City, hourly: list[str]) -> dict:
    """Query parameters for one Open-Meteo request; httpx encodes them into the URL."""
    return {
        "latitude": city.latitude,
        "longitude": city.longitude,
        "hourly": ",".join(hourly),
        "timezone": city.timezone,
    }


def fetch(url: str, params: dict, timeout: float = 10.0) -> httpx.Response:
    """Send one GET request. Raises httpx.HTTPStatusError on 4xx/5xx,
    httpx.TimeoutException if the server is too slow."""
    response = httpx.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response
