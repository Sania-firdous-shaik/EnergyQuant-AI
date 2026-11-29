"""Extract the immutable DE-LU zone period from the OPSD 2020-10-06 release."""

import argparse
import csv
from pathlib import Path

SOURCE_FIELDS = {
    "price": "DE_LU_price_day_ahead",
    "demand": "DE_LU_load_actual_entsoe_transparency",
    "demand_forecast": "DE_LU_load_forecast_entsoe_transparency",
    "solar": "DE_LU_solar_generation_actual",
    "wind": "DE_LU_wind_generation_actual",
}
START = "2018-10-01T00:00:00Z"
STOP = "2020-07-01T00:00:00Z"


def build(source, output):
    with source.open() as original, output.open("w", newline="") as destination:
        reader = csv.DictReader(original)
        writer = csv.DictWriter(destination, fieldnames=["timestamp", *SOURCE_FIELDS])
        writer.writeheader()
        count = 0
        for row in reader:
            timestamp = row["utc_timestamp"]
            if not START <= timestamp < STOP:
                continue
            record = {name: row.get(column, "") for name, column in SOURCE_FIELDS.items()}
            if not record["wind"]:
                parts = [row.get(f"DE_LU_wind_{kind}_generation_actual") for kind in ("onshore", "offshore")]
                record["wind"] = sum(map(float, parts)) if all(parts) else ""
            writer.writerow({"timestamp": timestamp, **record})
            count += 1
    if count != 15336:
        raise ValueError(f"Expected 15,336 hourly timestamps in the pinned release, received {count}.")
    return count


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    print(f"Extracted {build(args.source, args.output):,} UTC hours.")
