# Historical research sample

This is a derived 1,440-interval extract from 2020-01-01 00:00 UTC through 2020-02-29 23:00 UTC. It contains DE–LU market data and a central Germany weather reanalysis point. No synthetic values were inserted.

- Market data attribution. Open Power System Data. 2020. *Data Package Time series*. Version 2020-10-06. Primary source ENTSO-E Transparency. Source fields and original terms are in the [package metadata](https://doi.org/10.25832/time_series/2020-10-06).
- Weather attribution. Open-Meteo and the historical archive's upstream meteorological provider according to [Open-Meteo documentation](https://open-meteo.com/en/docs/historical-weather-api). Weather variables are joined by UTC interval.

Reproduce the extracted columns with the script below. The upstream market CSV is approximately 124 MiB. Open-Meteo may revise historical archive products over time.

```sh
mkdir -p datasets/raw
curl -fL 'https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv' -o datasets/raw/opsd.csv
curl -fL 'https://archive-api.open-meteo.com/v1/archive?latitude=51.16&longitude=10.45&start_date=2020-01-01&end_date=2020-02-29&hourly=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,wind_direction_10m,shortwave_radiation&wind_speed_unit=ms&timezone=GMT' -o datasets/raw/weather.json
python3 scripts/build_sample.py datasets/raw/opsd.csv datasets/raw/weather.json
```

This file is generated locally. A fresh checkout uses the deterministic synthetic demo. See [data licensing](../../documentation/DATA_LICENSES.md).
