# ADR 0004: Silver table design and time handling

Status: Accepted (2026-12-23)

## Context

Bronze holds raw Open-Meteo responses: one row per request, with the hourly data as parallel JSON lists
(`time`, `pm10`, `pm2_5`, ...). Silver must turn this into clean rows that can be analysed and joined.

We had to decide:

1. whether air quality and weather go into one table or two
2. whether forecasts and history go into the same tables
3. how to turn the times in bronze into correct UTC timestamps

For point 3 we inspected bronze before writing any code (B1 and B2 in `docs/sprints/sprint-2.md`).
The times look like `2025-07-01T00:00`, with no timezone. We had requested `timezone=Europe/Belgrade`,
so we expected Belgrade wall-clock time, which is UTC+1 in winter and UTC+2 in summer. The data says otherwise:

- All 150 bronze rows (fetched 2026-12-16 to 2026-12-18) have `utc_offset_seconds = 3600`
  (`GMT+1`), including the summer months.
- March 2025 and October 2025 have 744 hours for every city and source. Belgrade time would have
  743 (one hour skipped) and 745 (one hour repeated).
- `2025-03-30T02:00` exists in the data, although that hour does not exist in Belgrade.
  `2025-10-26T02:00` appears once, although in Belgrade it happens twice.
- Value comparison against a fresh request with `timezone=UTC`, for both sources: air quality
  (Prishtina PM10, 2025-07-01) and weather archive (Prishtina temperature and humidity, Peja temperature,
  2025-07-01; Prishtina temperature, 2025-01-15). In every case 24 of 24 hours match with a 1-hour shift,
  and at most 3 of 24 with a 2-hour shift.

So the times are UTC plus one fixed offset for the whole response, given in `utc_offset_seconds`,
with no daylight-saving changes.

Limits of this evidence: the value comparison covers only the cases listed above, not every row.
Why Open-Meteo used 3600 for summer months is not proven. A likely explanation is that it uses the
offset in force when the request is made (all requests were made in December).

## Decision

**Two tables, one per topic.** `silver.air_quality_hourly` and `silver.weather_hourly`
(`infra/postgres/init/03_silver.sql`). They come from different APIs and models and are loaded
independently. Combining them is a job for gold.

**History only.** The grain of both tables is one row per city and hour: `PRIMARY KEY (city, time_utc)`.
Forecasts have a different grain (city, hour, and when the forecast was made), because the same hour is
forecast many times. They are not loaded into these tables; they get their own tables later.

**Time handling.**

- Silver converts every bronze row with its own offset: `time_utc = time_local - utc_offset_seconds`.
  It never assumes `Europe/Belgrade` and never uses a hard-coded offset.
- From 2026-12-23, new requests ask for `timezone=UTC`, so new rows have `utc_offset_seconds = 0`
  and the same rule applies unchanged. The existing two years are not fetched again.
- Times are stored as `TIMESTAMPTZ`.

**Columns and constraints.**

- Measurements are `DOUBLE PRECISION` and may be `NULL`: a missing value is stored as unknown, not
  replaced or dropped.
- `CHECK` constraints reject impossible values: PM10, PM2.5, NO₂, AQI and wind speed `>= 0`;
  relative humidity `0–100`; temperature `-60–60` °C.
- `bronze_id` is a foreign key to `bronze.raw_api_responses(id)`: every silver row points to the raw
  response it came from.
- `loaded_at` records when silver loaded the row.

## Consequences

Gains:

- The primary key makes duplicate hours impossible in silver.
- Summer data is in the correct hour. Assuming `Europe/Belgrade` would have shifted every hour from
  April to October by one hour without any error, and failed on `2025-03-30T02:00`.
- One conversion rule works for old rows (offset 3600) and new rows (offset 0).
- Every value can be traced back to its bronze row, which keeps the promise of ADR 0001.
- The database itself rejects impossible values, even if the Python code has a bug.
- Each table can be reloaded or changed without touching the other.

Costs:

- Analysis that needs air quality and weather together needs a join (in gold).
- Forecasts have no silver table yet.
- Bronze now holds two time formats (fixed offset 3600 before 2026-12-23, UTC after). Silver must always
  read `utc_offset_seconds`; code that ignores it would be wrong for the old rows.
- A single value that breaks a `CHECK` makes the whole insert fail. How bad values are handled before
  loading is still open (D5, ADR 0005).
- Because of the foreign key, a bronze row cannot be deleted while silver rows point to it.
  This fits bronze being an unchanged record, but a clean-up of bronze would have to clear silver first.
- The temperature range is a judgement, not a physical limit. It may need to change for other regions.
- If Open-Meteo revises a month, bronze can hold two rows for the same city and hour. Silver must pick one
  (latest `ingested_at` wins, task D3).
