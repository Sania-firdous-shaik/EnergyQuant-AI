from datetime import date, timedelta
from functools import lru_cache
import io
import os
import time
import xml.etree.ElementTree as ET

import httpx
import pandas as pd

OPSD = "https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv"
WEATHER_FIELDS = {
    "temperature_2m": "temperature", "relative_humidity_2m": "humidity", "precipitation": "precipitation",
    "wind_speed_10m": "wind_speed", "wind_direction_10m": "wind_direction", "shortwave_radiation": "radiation",
}


@lru_cache(maxsize=32)
def download(url, params, ttl_bucket):
    for attempt in range(3):
        try:
            response = httpx.get(url, params=dict(params), timeout=30, follow_redirects=False)
            if response.status_code not in (429, 500, 502, 503, 504):
                if response.is_success:
                    return response.content
                raise ValueError(f"Data provider returned HTTP {response.status_code}.")
            delay = response.headers.get("Retry-After", "")
        except httpx.RequestError:
            delay = ""
        if attempt < 2:
            time.sleep(max(2**attempt, min(int(delay), 15)) if delay.isdigit() else 2**attempt)
    raise ValueError("The data provider did not respond after three attempts.")


def fetch(url, **params):
    return download(url, tuple(sorted(params.items())), int(time.time() // 3600))


def weather(start=None, end=None, forecast=False):
    params = dict(latitude=51.16, longitude=10.45, hourly=",".join(WEATHER_FIELDS),
                  wind_speed_unit="ms", timezone="GMT")
    if forecast:
        url = "https://api.open-meteo.com/v1/forecast"
        params["forecast_days"] = 7
    else:
        url = "https://archive-api.open-meteo.com/v1/archive"
        if start is None or end is None or not timedelta() <= end - start <= timedelta(days=365):
            raise ValueError("Choose an ordered weather date range of up to 366 days.")
        params.update(start_date=str(start), end_date=str(end))
    import json
    result = pd.DataFrame(json.loads(fetch(url, **params))["hourly"]).rename(columns=WEATHER_FIELDS)
    result["timestamp"] = result.pop("time") + ":00Z"
    return result


def entsoe_prices(start, end):
    token = os.getenv("ENTSOE_API_KEY")
    if not token:
        raise ValueError("Configure ENTSOE_API_KEY to retrieve ENTSO-E prices.")
    if not date(2018, 10, 1) <= start <= end or end - start > timedelta(days=30):
        raise ValueError("Choose a DE-LU price range of no more than 31 days, beginning October 2018 or later.")
    zone = "10Y1001A1001A82H"
    xml = fetch("https://web-api.tp.entsoe.eu/api", securityToken=token, documentType="A44",
                in_Domain=zone, out_Domain=zone, periodStart=start.strftime("%Y%m%d0000"),
                periodEnd=(end + timedelta(days=1)).strftime("%Y%m%d0000"))
    return parse_entsoe(xml, start, end)


def parse_entsoe(xml, start, end):
    root = ET.fromstring(xml)
    rows = []
    for series in root.findall("{*}TimeSeries"):
        if series.findtext("{*}currency_Unit.name") != "EUR" or series.findtext("{*}price_Measure_Unit.name") != "MWH":
            raise ValueError("ENTSO-E price units differ from EUR/MWh.")
        for period in series.findall("{*}Period"):
            first = pd.Timestamp(period.findtext("{*}timeInterval/{*}start"))
            stop = pd.Timestamp(period.findtext("{*}timeInterval/{*}end"))
            resolution = pd.Timedelta(period.findtext("{*}resolution"))
            points = sorted((int(point.findtext("{*}position")), float(point.findtext("{*}price.amount")))
                            for point in period.findall("{*}Point"))
            count = int((stop - first) / resolution)
            for i, (position, price) in enumerate(points):
                limit = position + 1
                if series.findtext("{*}curveType") == "A03":
                    limit = points[i+1][0] if i+1 < len(points) else count + 1
                for number in range(position, limit):
                    stamp = first + (number - 1) * resolution
                    if start <= stamp.date() <= end:
                        rows.append({"timestamp": stamp.isoformat(), "price": price})
    if not rows:
        raise ValueError("ENTSO-E returned no price observations for the requested UTC dates.")
    return pd.DataFrame(rows)


def smard_csv(content):
    raw = pd.read_csv(io.BytesIO(content), sep=";", decimal=",", thousands=".", encoding="utf-8-sig", na_values="-")
    date_columns = ("Start date", "Datum von")
    time_columns = ("Start time", "Uhrzeit von")
    date_column = next((name for name in date_columns if name in raw), None)
    time_column = next((name for name in time_columns if name in raw), None)
    price = next((name for name in raw if "germany/luxembourg" in name.lower() or
                  "deutschland/luxemburg" in name.lower()), None)
    if not price or not date_column:
        raise ValueError("Expected a SMARD day-ahead Germany/Luxembourg CSV export.")
    stamps = raw[date_column].astype(str) + (" " + raw[time_column].astype(str) if time_column else "")
    utc = pd.to_datetime(stamps, dayfirst=True, format="mixed").dt.tz_localize(
        "Europe/Berlin", ambiguous="infer", nonexistent="raise").dt.tz_convert("UTC")
    return pd.DataFrame({"timestamp": utc.astype(str), "price": raw[price]})
