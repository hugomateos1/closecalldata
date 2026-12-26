"""Altitude and weather of the ATP 500 editions (phase 2), from Open-Meteo.

python src/conditions.py    look up what is missing and save two CSV files in private/

The weekly update only loads those files. Run this again after changing
data/own/venues_500.csv, or when a new ATP 500 edition has been played.
The 14 events of phase 1 have their own tables, made in notebook 04.
"""
import json
import sqlite3
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

import pandas as pd

from checks import LIVE_DB, open_read_only
from clean import OWN_DIR, ROOT
from load import require_copy

VENUES_PATH = OWN_DIR / "venues_500.csv"
CACHE_PATH = ROOT / "data" / "cache" / "open_meteo_cache.json"  # shared with notebook 04
TABLES = {"event_venues_500": ROOT / "private" / "event_venues_500.csv",
          "edition_weather_500": ROOT / "private" / "edition_weather_500.csv"}
ARCHIVE_DELAY = 7  # days until the weather archive is complete

# TML marks these editions as outdoor, but they were played indoors
PLAYED_INDOORS = {("Tokyo", 2018)}


def get_json(url, cache):
    """Ask Open-Meteo once per address. Past weather and altitude do not change."""
    if url not in cache:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=60) as answer:
                    cache[url] = json.load(answer)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(5)
        time.sleep(0.3)  # be polite to a free service
    return cache[url]


def add_altitude(venues, cache):
    """Altitude of the ground at each venue's coordinates (a terrain model)."""
    url = "https://api.open-meteo.com/v1/elevation?latitude={}&longitude={}"
    altitude = [float(get_json(url.format(v.latitude, v.longitude), cache)["elevation"][0])
                for v in venues.itertuples()]
    return venues.assign(
        altitude_m=altitude, altitude_source="Open-Meteo elevation API (terrain model at the given coordinates)",
        licence="Own table; coordinates from the cited source; elevation by Open-Meteo.com "
                "(CC BY 4.0, non-commercial use)")


def match_venues(editions, venues):
    """Give every edition its venue. Stop if one has none, or more than one."""
    both = editions.merge(venues, left_on="name", right_on="tournament", how="left")
    both = both[both["year"].between(both["year_from"], both["year_to"])]
    count = both.groupby("tourney_id").size().reindex(editions["tourney_id"]).fillna(0)
    if (count != 1).any():
        raise ValueError(f"Editions without exactly one venue: {list(count[count != 1].index)}")
    return both


def summarise(hourly):
    """Averages from 11:00 to 19:00 local time, and days with more than 1 mm of rain."""
    w = pd.DataFrame(hourly)
    w["time"] = pd.to_datetime(w["time"])
    if w.isna().any().any():
        raise ValueError("The weather has empty hours")
    day = w[w["time"].dt.hour.between(11, 19)]
    rain = w.groupby(w["time"].dt.date)["precipitation"].sum()
    return {"temp_c": day["temperature_2m"].mean(), "humidity_pct": day["relative_humidity_2m"].mean(),
            "wind_kmh": day["wind_speed_10m"].mean(), "rain_days": int((rain > 1).sum()), "n_days": len(rain)}


def build_weather(editions, cache, today):
    """One row per outdoor edition, for the days on which it was played."""
    indoors = [(e.name, e.year) in PLAYED_INDOORS for e in editions.itertuples(index=False)]
    outdoor = editions[(editions["indoor_outdoor"] == "O") & ~pd.Series(indoors, index=editions.index)]
    outdoor = outdoor[outdoor["last_match"] <= (today - timedelta(days=ARCHIVE_DELAY)).isoformat()]
    rows = []
    for e in outdoor.itertuples():
        query = urllib.parse.urlencode({
            "latitude": e.latitude, "longitude": e.longitude, "start_date": e.first_match,
            "end_date": e.last_match, "timezone": "auto",
            "hourly": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m"})
        hourly = get_json("https://archive-api.open-meteo.com/v1/archive?" + query, cache)["hourly"]
        rows.append({"tourney_id": e.tourney_id, "name": e.name, "file_year": e.year, "venue": e.venue,
                     "city": e.city, "start_date": e.first_match, "end_date": e.last_match, **summarise(hourly)})
    return pd.DataFrame(rows).assign(
        source="Open-Meteo historical weather (open-meteo.com)",
        licence="Weather data by Open-Meteo.com (CC BY 4.0, non-commercial use)",
        method="Mean of hourly values between 11:00 and 19:00 local time, from the first to the last match day, at the "
               "venue coordinates; rain_days = days with more than 1 mm. Model data, not a station reading; "
               "roof closures not recorded.")


def update_conditions():
    """Look up altitude and weather, and save both tables."""
    con = open_read_only(LIVE_DB)
    try:
        editions = pd.read_sql("""
            SELECT tourney_id, name, year, indoor_outdoor, first_match, last_match
            FROM editions WHERE level = '500' AND year >= 2015 ORDER BY name, year
        """, con)
    finally:
        con.close()
    cache = json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}
    known = len(cache)
    try:
        venues = add_altitude(pd.read_csv(VENUES_PATH).drop(columns="altitude_source"), cache)
        weather = build_weather(match_venues(editions, venues), cache, date.today())
    finally:  # keep what was downloaded, even after an error
        if len(cache) > known:
            CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")
    for name, table in [("event_venues_500", venues), ("edition_weather_500", weather)]:
        table.to_csv(TABLES[name], index=False, encoding="utf-8")
        print(f"{name}: {len(table)} rows saved in {TABLES[name]}")


def load_conditions(db_path):
    """Load both files into a copy of the database."""
    con = sqlite3.connect(require_copy(db_path))
    try:
        for name, path in TABLES.items():
            if not path.exists():
                print(f"{name}: no file yet, run python src/conditions.py")
                continue
            table = pd.read_csv(path)
            table.to_sql(name, con, if_exists="replace", index=False)
            print(f"{name}: {len(table)} rows")
        con.commit()
    finally:
        con.close()


if __name__ == "__main__":
    update_conditions()
