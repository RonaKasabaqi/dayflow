# ADR 0002: httpx, psycopg 3 and a hand-written retry

Status: Accepted (2026-12-08)

## Context

The ingestion client calls the Open-Meteo APIs over HTTP and writes the responses to PostgreSQL.
For this we needed three things:

- an HTTP client: `requests` or `httpx`
- a PostgreSQL driver: `psycopg 3`, or an ORM such as `SQLAlchemy`
- retry with backoff for temporary failures: a library such as `tenacity`, or our own code

The project is a learning project, so it matters that we understand every part, not only that it works.

## Decision

- **httpx** for HTTP. Timeouts are set explicitly on every call, and timeouts, connection errors and
  bad status codes are raised as separate exception types that the retry logic can tell apart.
  It also supports async, which we may need later.
- **psycopg 3 with plain SQL**. We have a few tables and simple inserts, so an ORM would add more
  than it gives. psycopg passes values as parameters (no SQL injection), stores Python dicts as
  JSONB, and has explicit transactions.
- **Our own retry loop** (`fetch_with_retry` in `ingestion/client.py`, about 20 lines). It retries
  timeouts, connection errors, 429 and 5xx with exponential backoff (1 s, 2 s, ...) and raises
  other errors such as 400 at once.

## Consequences

Gains:

- We understand exactly when a request is retried and when it fails, and the tests check this.
- Few dependencies: five packages in `requirements.txt`.
- The SQL we run is the SQL we wrote, which makes problems easy to debug in `psql`.

Costs:

- Our retry is simpler than `tenacity`: no random jitter and no support for the `Retry-After` header.
  If many jobs retry at the same time, or an API asks us to wait, we would need to add this or switch.
- SQL in Python strings is only checked when it runs. A typo in a column name shows up as a runtime error.
- There is no migration tool. The schema lives in `infra/postgres/init/`, which only runs on an empty
  database volume, so schema changes later need a migration tool (for example Alembic) or a manual step.
