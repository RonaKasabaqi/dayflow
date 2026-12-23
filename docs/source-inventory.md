# Source inventory

| Source | URL | API? | Format | License / terms | Update frequency | Auth | Limits | Status |
|---|---|---|---|---|---|---|---|---|
| Open-Meteo Forecast + Historical Weather | https://open-meteo.com | Yes | JSON | CC BY 4.0, attribution required (credit + licence link + note changes). Free API non-commercial only. History: cite Copernicus Climate Change Service (ERA5). | hourly | none | Free: 600/min, 5,000/h, 10,000/day, 300,000/month, per IP | in use since 2026-12-16 |
| Open-Meteo Air Quality | https://open-meteo.com | Yes | JSON | CC BY 4.0, attribution required (credit + licence link + note changes). Free API non-commercial only. Must also credit CAMS ENSEMBLE data provider. | hourly | none | Free: 600/min, 5,000/h, 10,000/day, 300,000/month, per IP | in use since 2026-12-16 |
| Sensor.Community | | ? | ? | ? | ? | ? | ? | to verify |
| OpenAQ | | ? | ? | ? | ? | ? | ? | to verify |
| Kosovo official portal | https://airqualitykosova.rks-gov.net | ? | ? | ? | ? | ? | ? | to verify |
| KOSAVA | | ? | ? | ? | ? | ? | ? | not verified, may be Serbian |

Sources for the Open-Meteo rows (checked 2026-12-18): https://open-meteo.com/en/terms,
https://open-meteo.com/en/pricing, https://open-meteo.com/en/docs/air-quality-api,
https://open-meteo.com/en/docs/historical-weather-api

Our usage: the backfill makes 144 requests in about 2–3 minutes (about 50–70 per minute); a forecast run for
all cities makes 6 requests. Both are far below the free limits.
