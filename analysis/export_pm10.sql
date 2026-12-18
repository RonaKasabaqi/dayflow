COPY (
  SELECT
    r.city,
    t.value::timestamp AS local_time,
    p.value::numeric   AS pm10
  FROM bronze.raw_api_responses r,
       jsonb_array_elements_text(r.response->'hourly'->'time') WITH ORDINALITY AS t(value, idx),
       jsonb_array_elements_text(r.response->'hourly'->'pm10') WITH ORDINALITY AS p(value, idx2)
  WHERE r.source = 'open-meteo-air-history'
    AND t.idx = p.idx2
  ORDER BY r.city, local_time
) TO STDOUT WITH CSV HEADER;
