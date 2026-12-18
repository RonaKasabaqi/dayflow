# ADR 0003: Idempotent bronze writes and monthly backfill chunks

Status: Accepted (2026-12-16)

## Context

The ingestion CLI will be run again and again: by hand, later by a scheduler, and again after a failure.
Running the same command twice must not create duplicate rows, or every value in silver would be counted twice.

Open-Meteo responses contain `generationtime_ms`, which changes on every call even when the data is the same.
Comparing whole responses would therefore never find a duplicate.

The backfill covers two years for three cities. The API can return two years in one request, but if that
request fails halfway through a run, all of it has to be fetched again.

## Decision

- Each response is stored in `bronze.raw_api_responses` with a SHA-256 `payload_hash`. The hash is computed
  from the JSON with sorted keys, without the fields listed in `VOLATILE_FIELDS` (now only `generationtime_ms`).
  The full response, including those fields, is still stored.
- The table has `UNIQUE (source, city, payload_hash)`, and inserts use `ON CONFLICT DO NOTHING`.
  A duplicate is skipped and logged, not treated as an error.
- The backfill is split into calendar months (`ingestion/dates.py`), one request per source, city and month.
  Each city and month is saved in its own transaction, with a 0.5 s pause between chunks.
- History uses its own source names (`open-meteo-weather-archive`, `open-meteo-air-history`), separate
  from the forecast (`open-meteo-weather`, `open-meteo-air`).

## Consequences

Gains:

- Any command can be run again safely. After a failure, the same backfill command can simply be run again:
  months that were already saved are skipped, and only the missing ones are added.
- A failed request costs one month for one city, not the whole backfill.
- Each forecast that changes is kept as a new row, so bronze holds the history of forecasts.
- Forecast and history can be told apart by `source` alone.

Costs:

- The backfill makes 144 requests instead of 6 and takes about two to three minutes.
- A rerun still calls the API for every month; the duplicate is only detected when saving.
  Skipping months that are already in bronze before calling the API would need an extra check.
- `VOLATILE_FIELDS` must be kept up to date. If a source adds another field that changes on every call,
  duplicates are no longer detected, and nothing fails to warn us.
- Deduplication only catches identical data. If Open-Meteo revises recent history, the same month is stored
  again with new values, so silver must decide which row wins (for example, the latest `ingested_at`).
- Skipped inserts still use up ids from the sequence, so ids have gaps and must not be used to count rows.
