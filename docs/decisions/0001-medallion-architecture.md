# ADR 0001: Medallion architecture (bronze / silver / gold)

Status: Accepted (2026-12-06)

## Context

DayFlow will combine data from several sources (Open-Meteo now; OpenAQ, Sensor.Community and the
Kosovo air quality portal later). They use different formats, units and update frequencies.
Values can be missing, and Open-Meteo returns timestamps in local time without a timezone.
The forecast API only returns the current forecast: a response that is not stored cannot be
fetched again later. We need to clean the data without losing the original, and to be able to
redo the cleaning when we find a bug.

## Decision

Raw data is stored as received (bronze), cleaned and validated (silver), then modelled for analytics (gold).

## Consequences

Gains:

- If the cleaning code has a bug, silver and gold can be rebuilt from bronze without calling the APIs again.
- Every value in gold can be traced back to the raw response it came from (lineage).
- Each layer has one job, so it is easier to test and to change.

Costs:

- The same data is stored more than once, which uses more disk space. With our volume (a few MB) this is small.
- There are more tables and more code to maintain, and a change in a source can affect all three layers.
- Data reaches gold later than it would with a single direct load.
