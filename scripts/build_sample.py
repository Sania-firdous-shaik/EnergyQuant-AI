"""Extract a reproducible DE-LU sample from the OPSD release and Open-Meteo archive."""
import argparse
import csv
import json
from pathlib import Path

COLUMNS = {
    "DE_LU_price_day_ahead": "price", "DE_LU_load_actual_entsoe_transparency": "demand",
    "DE_LU_solar_generation_actual": "solar",
}
WEATHER = {
    "temperature_2m": "temperature", "relative_humidity_2m": "humidity", "precipitation": "precipitation",
    "wind_speed_10m": "wind_speed", "wind_direction_10m": "wind_direction", "shortwave_radiation": "radiation",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("opsd", type=Path)
    parser.add_argument("weather", type=Path)
    parser.add_argument("--header", type=Path, help="Optional complete file supplying the original CSV header")
    parser.add_argument("--output", type=Path, default=Path("datasets/sample/history.csv"))
    args = parser.parse_args()
    weather = json.loads(args.weather.read_text())["hourly"]
    times = {value + ":00Z": i for i, value in enumerate(weather["time"])}
    records = []
    with args.opsd.open() as source:
        if args.header:
            with args.header.open() as header:
                fieldnames = next(csv.reader(header))
            source.readline()
        else:
            fieldnames = None
        for row in csv.DictReader(source, fieldnames=fieldnames):
            stamp = row["utc_timestamp"]
            if stamp not in times:
                continue
            wind = [row[f"DE_LU_wind_{side}_generation_actual"] for side in ("onshore", "offshore")]
            records.append({
                "timestamp": stamp, **{short: row[field] for field, short in COLUMNS.items()},
                "wind": sum(map(float, wind)) if all(wind) else "",
                **{short: weather[field][times[stamp]] for field, short in WEATHER.items()},
            })
    if len(records) != len(times):
        raise SystemExit(f"Expected {len(times)} matched timestamps, found {len(records)}.")
    with args.output.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    main()
