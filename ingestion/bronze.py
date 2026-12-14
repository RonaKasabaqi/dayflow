"""Save raw API responses to the bronze layer."""

import hashlib
import json

import httpx
import psycopg
from psycopg.types.json import Jsonb

from ingestion.config import City

# Fields that change on every call even when the data is the same.
VOLATILE_FIELDS = {"generationtime_ms"}

INSERT_SQL = """
    INSERT INTO bronze.raw_api_responses
        (source, city, request_url, requested_lat, requested_lon, http_status, response, payload_hash)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (source, city, payload_hash) DO NOTHING
    RETURNING id
"""


def payload_hash(data: dict) -> str:
    """SHA-256 of the payload without volatile fields, used to detect duplicates."""
    stable = {k: v for k, v in data.items() if k not in VOLATILE_FIELDS}
    text = json.dumps(stable, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def save_raw(conn: psycopg.Connection, source: str, city: City, response: httpx.Response) -> int | None:
    """Insert one raw API response. Returns the new id, or None if it was a duplicate."""
    data = response.json()
    cur = conn.execute(
        INSERT_SQL,
        (
            source,
            city.key,
            str(response.url),
            city.latitude,
            city.longitude,
            response.status_code,
            Jsonb(data),
            payload_hash(data),
        ),
    )
    row = cur.fetchone()
    return row[0] if row else None
