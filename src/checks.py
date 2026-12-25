"""Checks that must pass before a new database can replace tennis.db.

Each check returns a list of problems. An empty list means it passed.
This file only reads. Try it with:  python src/checks.py
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from clean import ROOT, clean_matches, read_raw, read_tournaments

LIVE_DB = ROOT / "data" / "db" / "tennis.db"
MATCH_KEY = ["tourney_id", "round", "winner_id", "loser_id", "file_year"]
MAX_EVENT_DAYS = 21


def open_read_only(db_path):
    db_path = Path(db_path).resolve()
    return sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)


def check_clean(clean):
    """Check the clean table before it is written."""
    problems = []
    repeated = int(clean.duplicated(subset=MATCH_KEY).sum())
    if repeated:
        problems.append(f"{repeated} repeated matches")
    for col in ["round_order", "surface", "event_no", "winner_id", "loser_id"]:
        missing = int(clean[col].isna().sum())
        if missing:
            problems.append(f"{missing} rows without {col}")

    days = clean.groupby("tourney_id")["date"].agg(lambda d: (d.max() - d.min()).days)
    for tourney_id in days[days > MAX_EVENT_DAYS].index:
        problems.append(f"{tourney_id} lasts {days[tourney_id]} days; one of its dates is probably wrong")
    return problems


def check_counts(db_path, expected):
    """Cleaned rows, matches, elo_long and elo_long_v1 must hold the same matches."""
    problems = []
    con = open_read_only(db_path)
    try:
        n = con.execute("SELECT COUNT(*) FROM matches").fetchone()[0]
        print("cleaned rows:", expected, "| matches:", n)
        if n != expected:
            problems.append(f"matches has {n} rows, expected {expected}")
        for table in ["elo_long", "elo_long_v1"]:
            rows, ids = con.execute(f"SELECT COUNT(*), COUNT(DISTINCT match_id) FROM {table}").fetchone()
            print(f"{table}: {ids} matches in {rows} rows")
            if ids != expected or rows != 2 * expected:
                problems.append(f"{table} has {ids} matches in {rows} rows, expected {expected} in {2 * expected}")
    finally:
        con.close()
    return problems


def season_changes(old_db, clean):
    """Compare the number of matches per season: old database against new data."""
    con = open_read_only(old_db)
    try:
        old = pd.read_sql("SELECT file_year, COUNT(*) AS old FROM matches GROUP BY file_year", con)
    finally:
        con.close()
    new = clean.groupby("file_year").size().rename("new").reset_index()
    table = old.merge(new, on="file_year", how="outer").fillna(0).astype(int)
    table["change"] = table["new"] - table["old"]
    return table


def check_seasons(changes, current_year):
    """Report every change in the number of matches, and decide which ones stop the run.

    Old seasons: any change is allowed. It is printed, and the Elo is rebuilt anyway.
    Current season: it may grow or stay the same, but not shrink.
    A season that disappears completely means a missing file, so it stops the run.
    """
    problems = []
    for row in changes.itertuples():
        if row.change != 0:
            print(f"season {row.file_year}: {row.old} -> {row.new} matches ({row.change:+d})")
        if row.new == 0:
            problems.append(f"season {row.file_year} has no matches; is the file missing?")
        elif row.file_year == current_year and row.change < 0:
            problems.append(f"current season {row.file_year} lost {-row.change} matches")
    return problems


if __name__ == "__main__":
    clean = clean_matches(read_raw(), read_tournaments())
    problems = check_clean(clean) + check_counts(LIVE_DB, len(clean))

    changes = season_changes(LIVE_DB, clean)
    print("seasons with changes:", int((changes["change"] != 0).sum()))
    problems += check_seasons(changes, current_year=int(clean["file_year"].max()))

    if problems:
        print("FAILED")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("OK: all checks passed")
