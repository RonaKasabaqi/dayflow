# ADR 0005: Handling bad and unusual values in silver

Status: Accepted (2026-12-28)

## Context

Silver promises clean data, but "clean" has to be defined. Problems can be of different kinds:

- **impossible values**, such as a negative PM2.5 or a humidity of 104 %
- **unusual but possible values**, such as a very high PM10 during a smog episode
- **structural problems**: the same hour twice, a missing hour, or a response whose lists differ in length

The silver tables have `CHECK` constraints (ADR 0004). If one impossible value reaches the database,
the whole insert fails. Bad values therefore have to be found in Python, before loading.

We measured the two years of history in bronze (2024-12 to 2026-11, three cities, 52,560 hours per variable):

| Variable | min | median | 99 % | 99.9 % | max |
|---|---|---|---|---|---|
| PM10 (µg/m³) | 1.1 | 14.2 | 90.0 | 144.2 | 297.2 |
| PM2.5 (µg/m³) | 1.1 | 11.5 | 84.0 | 132.5 | 252.4 |
| NO₂ (µg/m³) | 0.2 | 4.9 | 40.9 | 62.6 | 83.3 |
| European AQI | 12 | 36 | 78 | 97.4 | 145 |
| relative humidity (%) | 11 | 67 | 99 | 100 | 100 |
| temperature (°C) | −11.2 | 11.7 | 33.3 | 36.7 | 39.9 |
| wind speed (km/h) | 0.0 | 3.8 | 21.0 | 26.9 | 31.6 |

There are no impossible values and no missing values. The most extreme hours look like real events, not
errors: PM10 297.2 and PM2.5 252.4 in Prishtina on 2025-12-19 around 21:00–22:00 UTC (a winter evening),
and 39.9 °C in Prizren and Prishtina at the same hour on 2025-07-26 (a heatwave).

## Decision

| Problem | What silver does | Where in the code |
|---|---|---|
| Impossible value | set that value to `NULL`, keep the rest of the row, report it | `null_impossible`, `IMPOSSIBLE_LIMITS` |
| Unusual value | keep it unchanged, report it as a warning | `flag_suspicious`, `SUSPICIOUS_LIMITS` |
| Same city and hour twice | the latest `ingested_at` wins, `bronze_id` breaks ties | `keep_latest` |
| Missing hour | report it, do not fill it | reconciliation (task E3) |
| Lists of different length | stop with an error that names the lists | `hourly_frame` |

All functions are in `processing/transform.py`. Each report contains city, `time_utc`, column, value and
`bronze_id`, so the original value can be found in bronze.

**Impossible limits** are the same as the `CHECK` constraints in `infra/postgres/init/03_silver.sql`:
PM10, PM2.5, NO₂, AQI and wind speed `>= 0`; humidity `0–100`; temperature `−60–60` °C.
Values on the limit (for example exactly 0 or exactly 100) are valid.

**Suspicious limits** are about twice the most extreme value seen in the two years:
PM10 > 600, PM2.5 > 500, NO₂ > 200, AQI > 300, temperature < −35 or > 45 °C, wind > 100 km/h.
Humidity has no suspicious limit, because its impossible limits already cover the whole range.

We chose `NULL` over the two alternatives:

- **dropping the whole row** would also lose the good values measured in the same hour
- **a quarantine table** would add a table and code for a problem we do not have yet; the original value
  is never lost, because it stays in bronze and `bronze_id` points to it

## Consequences

Gains:

- One bad value no longer stops the load, and it does not remove the good values next to it.
- Real extreme events, such as the worst smog hours, stay in silver. They are what this project is about.
- On the current history, both checks report nothing (0 impossible, 0 suspicious values), so any future
  report is worth looking at, not noise.
- Every reported value can be traced back to its bronze row.
- The same limits are checked twice: in Python before loading, and by `CHECK` in the database.

Costs:

- In silver, a `NULL` from a removed impossible value looks the same as a value the source never sent.
  To tell them apart you have to read the report or go back to bronze.
- The limits are defined in two places (`transform.py` and `03_silver.sql`) and must be changed together.
- The suspicious limits are a judgement based on two years of model data for three cities. Station data
  (OpenAQ, Sensor.Community) can show sharper spikes and errors, so the limits will need review when
  those sources are added.
- A suspicious value is loaded even if it is in fact an error. Only the warning tells you to check it.
- When a new source produces many bad values, a quarantine table becomes worth its cost. This ADR should
  then be replaced.
