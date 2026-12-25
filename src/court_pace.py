"""Court Pace Index (CPI) from courtspeed.com: the only source we use.

The full table is PRIVATE: it stays in private/ and in the database. Never publish it.
python src/court_pace.py    download the values and show what changed
"""
import json
import re
import sqlite3
import urllib.request
from datetime import date

import pandas as pd

from clean import ROOT
from load import require_copy

URL = "https://courtspeed.com/"
CSV_PATH = ROOT / "private" / "court_pace.csv"
LICENCE = "Third-party values (courtspeed.com, 'Educational use only'); private, do not publish the table"

# Name on courtspeed.com -> event_no in our tournaments table
EVENTS = {
    "Australian Open": "580", "Roland Garros": "520", "Wimbledon": "540", "US Open": "560",
    "Indian Wells": "404", "Miami": "403", "Monte Carlo": "410", "Madrid": "1536", "Rome": "416",
    "Canadian Open": "421", "Cincinnati": "422", "Shanghai": "5014", "Paris": "352", "ATP Finals": "605",
}


def read_page(html, day):
    """Take the CPI values out of the page. Years without a value are left out."""
    found = re.search(r'id="cs-data">(.*?)</script>', html, re.S)
    if not found:
        raise ValueError("courtspeed.com has changed its page; the values were not found")
    rows = []
    for key, values in json.loads(found.group(1))["D"].items():
        event, year = key.split("|")
        if event not in EVENTS:
            raise ValueError(f"New event on courtspeed.com: {event}. Add it to EVENTS.")
        if values["cpi"] is not None:
            rows.append((EVENTS[event], event, int(year), float(values["cpi"])))
    table = pd.DataFrame(rows, columns=["event_no", "event", "year", "cpi"])
    if table.empty or not table["cpi"].between(10, 70).all():
        raise ValueError("The CPI values look wrong (none, or outside 10-70)")
    return table.assign(source=URL, date_consulted=day, licence=LICENCE)


def compare(old, new):
    """Print new and changed values. Return the values that disappeared."""
    both = old.merge(new, on=["event_no", "year"], how="outer", suffixes=("_old", "_new"))
    for r in both.itertuples():
        if pd.isna(r.cpi_old):
            print(f"  new: {r.event_new} {r.year} = {r.cpi_new}")
        elif not pd.isna(r.cpi_new) and r.cpi_old != r.cpi_new:
            print(f"  changed: {r.event_new} {r.year} {r.cpi_old} -> {r.cpi_new}")
    gone = both[both["cpi_new"].isna()]
    return [f"{r.event_old} {r.year}" for r in gone.itertuples()]


def update_court_pace(path=CSV_PATH):
    """Download the values and save them. The old file stays if anything looks wrong."""
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        new = read_page(answer.read().decode("utf-8"), date.today().isoformat())
    if path.exists():
        gone = compare(pd.read_csv(path, dtype={"event_no": str}), new)
        if gone:
            raise ValueError(f"Values disappeared from courtspeed.com: {gone}")
    new.to_csv(path, index=False, encoding="utf-8")
    print(f"court pace: {len(new)} values saved in {path}")


def load_court_pace(db_path, path=CSV_PATH):
    """Load the values into a copy of the database.

    paris_cpi and finals_cpi become views of court_pace, so notebooks 04 and 07
    can still use those names without keeping a second copy of the values.
    """
    table = pd.read_csv(path, dtype={"event_no": str})
    con = sqlite3.connect(require_copy(db_path))
    try:
        table.to_sql("court_pace", con, if_exists="replace", index=False)
        for name, event_no in [("paris_cpi", "352"), ("finals_cpi", "605")]:
            kind = con.execute("SELECT type FROM sqlite_master WHERE name = ?", (name,)).fetchone()
            if kind:
                con.execute(f"DROP {kind[0]} {name}")
            con.execute(f"""
                CREATE VIEW {name} AS
                SELECT year, cpi, source, 1 AS "primary", 'no' AS doubtful, NULL AS notes, date_consulted, licence
                FROM court_pace WHERE event_no = '{event_no}'
            """)
        # Two saved result tables also hold the Finals pace: keep them equal
        for name in ["finals_raw_by_edition", "finals_serve_by_edition"]:
            if con.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (name,)).fetchone():
                con.execute(f"UPDATE {name} SET cpi = (SELECT cpi FROM finals_cpi WHERE year = file_year)")
        con.commit()
    finally:
        con.close()
    print(f"court_pace: {len(table)} rows")


if __name__ == "__main__":
    update_court_pace()
