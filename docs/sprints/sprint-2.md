# Sprint 2: Silver layer

Status: Planned (2026-12-18)

## Goal

Turn the raw JSON in bronze into clean, validated tables with **one row per city and hour, in UTC**.
Silver is the input for analysis, dbt models (gold) and dashboards.

From bronze (parallel lists, local time without timezone):

```json
{"hourly": {"time": ["2025-01-01T00:00", "2025-01-01T01:00"],
            "pm2_5": [45.2, 47.8], "pm10": [61.0, 64.3]}}
```

To silver (one row per hour, UTC):

```
city      | time_utc               | pm2_5 | pm10
prishtina | 2024-12-31 23:00+00    | 45.2  | 61.0
prishtina | 2025-01-01 00:00+00    | 47.8  | 64.3
```

## Definition of done

- `python -m processing --city all` fills silver from bronze
- running it a second time changes nothing (idempotent)
- validation reports bad values instead of loading them silently
- silver matches bronze: 52,560 hours per history source, no gaps
- tests pass, README, ADRs and journal are updated

## Roles

- **Me (Ronak):** core logic, data modelling, tests
- **Claude:** explains first, reviews after, finds bugs, suggests tests, drafts docs on request

Legend: ✍️ I write it · 🤝 we decide together, I write it · 🔧 Claude

## Tasks

### A. Warm-up (Sprint 1 leftovers)

- [ ] A1 ✍️ Smoke test for the CLI: import `ingestion.__main__` and run `--help`
- [ ] A2 ✍️ Open-Meteo license and rate limits in `docs/source-inventory.md`
- [ ] A3 🔧 Add `pandas` to `requirements.txt`

### B. Explore before building

- [ ] B1 ✍️ Inspect bronze with JSONB queries: keys, list lengths, `null` values
- [ ] B2 🤝 Daylight-saving investigation: what does Open-Meteo return around the October 2025 change
  (repeated hour?) and the March change (missing hour?). `utc_offset_seconds` is one value per response,
  which is wrong for part of those months.

### C. Design the silver tables

- [ ] C1 🤝 Structure: one table or separate weather and air tables; forecast and history apart
- [ ] C2 ✍️ `infra/postgres/init/03_silver.sql`: tables, types, primary key `(city, time_utc)`, constraints
- [ ] C3 ✍️ Apply it to the running database with `psql -f` (init scripts only run on an empty volume)
- [ ] C4 ✍️ ADR 0004: silver table design

### D. Transformation (pure functions, no database)

- [ ] D1 ✍️ Unpack one bronze response into a DataFrame, one row per hour
- [ ] D2 ✍️ Convert local time to UTC, including daylight-saving hours (based on B2)
- [ ] D3 ✍️ Deduplicate: for the same city and hour, the latest `ingested_at` wins (see ADR 0003)
- [ ] D4 🤝 Validation rules: PM ≥ 0, humidity 0–100, realistic temperature, no duplicate or missing hours
- [ ] D5 🤝 Bad rows: drop and log, set to `NULL`, or a quarantine table → ADR 0005

### E. Load and run

- [ ] E1 ✍️ Idempotent load with `INSERT ... ON CONFLICT (city, time_utc) DO UPDATE`
- [ ] E2 ✍️ CLI: `python -m processing --city all`
- [ ] E3 ✍️ Reconcile silver with bronze: row counts per city and source, gap check

### F. Tests (written together with D and E, not at the end)

- [ ] F1 ✍️ Tests for D1–D4 with a small hand-made bronze response
- [ ] F2 ✍️ Daylight-saving test across the October change
- [ ] F3 ✍️ Break the code on purpose and watch the tests fail

### G. Close the sprint

- [ ] G1 ✍️ README: silver section and how to run `processing`
- [ ] G2 ✍️ ADRs 0004 and 0005
- [ ] G3 ✍️ Journal entries
- [ ] G4 ✍️ Rebuild the PM10 chart from silver instead of bronze

## Order and estimate

```
A → B → C → D (+F) → E (+F) → G
1d   1d   1d   3–4d     1–2d     1d     about 1.5–2 weeks
```

Hardest parts: B2 and D2 (daylight saving), D5 (bad data). These need judgement, not only code.

## What I will learn

**Data engineering**
- why bronze stays raw and cleaning happens in silver
- data modelling: the grain ("one row = one city + one hour"), primary keys, table layout
- idempotent transformations with upserts
- deduplication with a written rule ("latest version wins")
- data quality: validation rules, completeness checks, handling bad data
- reconciliation: proving silver matches bronze
- schema changes on a running database, and why migration tools exist

**Time and timezones**
- naive vs timezone-aware timestamps
- UTC as the storage standard
- daylight saving: the missing hour in March, the repeated hour in October
- `TIMESTAMPTZ` vs `TIMESTAMP` in PostgreSQL

**Python and Pandas**
- DataFrames: rows, columns, types
- building a DataFrame from JSON lists
- `pd.to_datetime`, `tz_localize`, `tz_convert`
- filtering, `drop_duplicates`, `sort_values`, `groupby`
- missing values: `NaN`, `None`, `NULL`
- moving data between Pandas and PostgreSQL

**SQL**
- JSONB queries: `->`, `->>`, `jsonb_array_length`
- `CREATE TABLE` with `PRIMARY KEY` and `CHECK` constraints
- upserts with `ON CONFLICT ... DO UPDATE`
- checking data with `GROUP BY`, `COUNT` and gap detection

**Testing**
- fixtures with small hand-made data
- edge cases: daylight saving, empty responses, `null` values
- comparing DataFrames in tests

**Habits**
- investigate before building
- decide, then record the decision in an ADR
- small steps: write, test, commit
