# Germany–Luxembourg historical benchmark

The locally reproduced extract contains 15,336 UTC delivery hours from 1 October 2018 through 30 June 2020. It contains day-ahead price, actual load, the archived day-ahead load forecast, actual wind and actual solar. Missing observations are kept as blanks. Forecast issue times are unavailable in this archive, so the archived load forecast is displayed as descriptive data and excluded from predictive inputs.

Source attribution is Open Power System Data (2020), Time Series, release 2020-10-06, derived from the ENTSO-E Transparency Platform. [Dataset metadata and source terms](https://doi.org/10.25832/time_series/2020-10-06)

Reproduce with the 124 MB hourly source file.

```sh
curl --fail --location --retry 3 https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv -o datasets/raw/opsd-2020-10-06.csv
python3 scripts/build_benchmark.py datasets/raw/opsd-2020-10-06.csv datasets/benchmark/opsd-de-lu.csv
.venv/bin/python scripts/benchmark_models.py datasets/benchmark/opsd-de-lu.csv --extended
```

Use Data Explorer to import and merge matching UTC weather archives. Open-Meteo reanalysis describes past weather and remains excluded from the primary forecast features. Model inputs assume a conservative observation delay because this archive provides delivery timestamps and lacks historical publication timestamps. The earlier two-month sample remains a separate snapshot.

See [data licensing](../../documentation/DATA_LICENSES.md) before sharing a derived file.
