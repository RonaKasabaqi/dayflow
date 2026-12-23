-- Silver: cleaned history, one row per city and hour, in UTC.
-- Forecasts are not stored here (different grain, see ADR 0004).

CREATE TABLE IF NOT EXISTS silver.air_quality_hourly (
    city              TEXT             NOT NULL,
    time_utc          TIMESTAMPTZ      NOT NULL,
    pm10              DOUBLE PRECISION CHECK (pm10 >= 0),
    pm2_5             DOUBLE PRECISION CHECK (pm2_5 >= 0),
    nitrogen_dioxide  DOUBLE PRECISION CHECK (nitrogen_dioxide >= 0),
    european_aqi      DOUBLE PRECISION CHECK (european_aqi >= 0),
    bronze_id         BIGINT           NOT NULL REFERENCES bronze.raw_api_responses (id),
    loaded_at         TIMESTAMPTZ      NOT NULL DEFAULT now(),
    PRIMARY KEY (city, time_utc)
);

CREATE TABLE IF NOT EXISTS silver.weather_hourly (
    city                  TEXT             NOT NULL,
    time_utc              TIMESTAMPTZ      NOT NULL,
    temperature_2m        DOUBLE PRECISION CHECK (temperature_2m BETWEEN -60 AND 60),
    relative_humidity_2m  DOUBLE PRECISION CHECK (relative_humidity_2m BETWEEN 0 AND 100),
    wind_speed_10m        DOUBLE PRECISION CHECK (wind_speed_10m >= 0),
    bronze_id             BIGINT           NOT NULL REFERENCES bronze.raw_api_responses (id),
    loaded_at             TIMESTAMPTZ      NOT NULL DEFAULT now(),
    PRIMARY KEY (city, time_utc)
);
