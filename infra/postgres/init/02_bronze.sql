CREATE TABLE IF NOT EXISTS bronze.raw_api_responses (
    id              BIGSERIAL PRIMARY KEY,
    source          TEXT        NOT NULL,
    city            TEXT        NOT NULL,
    request_url     TEXT        NOT NULL,
    requested_lat   DOUBLE PRECISION NOT NULL,
    requested_lon   DOUBLE PRECISION NOT NULL,
    http_status     INTEGER     NOT NULL,
    response        JSONB       NOT NULL,
    payload_hash    TEXT        NOT NULL,
    ingested_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source, city, payload_hash)
);

CREATE INDEX IF NOT EXISTS idx_raw_source_city_time
    ON bronze.raw_api_responses (source, city, ingested_at DESC);
