"""Save the weekly results as small files with aggregates only.

The CSV files are for us. elo_sensitivity.json and elo_history.json have the
format the website reads.

Example:  python src/export.py path/to/database.db path/to/folder
"""
import json
import sys
from pathlib import Path

import pandas as pd

from checks import open_read_only
from elo import build_history, build_period, rank_range, ranking, read_games

CREDIT = "Data source: TennisMyLife — https://stats.tennismylife.org"
LICENCE = "Derived aggregate; non-commercial, see data/Sources.md"

# Texts of the website files (the same as in notebook 08)
SITE_SOURCE = "Calculated from TennisMyLife match data"
SITE_LICENCE = "Derived from TML data; non-commercial use only; credit TennisMyLife"

# Columns that would reveal single matches or match-level ratings
FORBIDDEN = {"match_id", "match_num", "winner_id", "loser_id", "winner_name", "loser_name", "opponent_id",
             "score", "round", "elo_before", "elo_after", "expected", "expected_raw",
             "surf_offset_before", "surf_offset_after"}


def build_rankings(long, players, games):
    """Latest top 20: overall (with rank range) and per surface. Also return the full rank ranges."""
    latest = long["tourney_start"].max()
    frames = []
    for surface in [None, "Hard", "Clay", "Grass"]:
        d = ranking(long, players, latest, surface)
        table = pd.DataFrame({
            "as_of": latest, "ranking": surface or "Overall", "rank": d["rank"], "name": d["name"],
            "rating": d["rating"].round(), "matches_52w": d["matches_52w"],
            "last_tournament": d["last_start"], "note": d["note"]})
        if surface is None:
            ranges = rank_range(games, d)
            table["rank_low"], table["rank_high"] = ranges["low_5pct"].values, ranges["high_95pct"].values
        frames.append(table)
    return pd.concat(frames, ignore_index=True), ranges.rename_axis("player_id").reset_index()


def website_file(table, title, note, snapshot_date):
    """Put a table in the format of the website files: a meta part and the rows."""
    return {"meta": {"title": title, "snapshot_date": snapshot_date, "source": SITE_SOURCE,
                     "licence": SITE_LICENCE, "credit": CREDIT, "note": note,
                     "n_rows": len(table), "columns": list(table.columns)},
            "rows": json.loads(table.to_json(orient="records"))}


def build_calendar(con, year):
    """The season's tournaments in date order: one row per tournament, no results."""
    return pd.read_sql("""
        SELECT name AS tournament, level, phase, surface, indoor_outdoor, draw_size,
               first_match, last_match, matches, final
        FROM editions WHERE year = ? ORDER BY first_match, tourney_id
    """, con, params=[year])


def export_all(db_path, folder):
    """Write every file and return the folder."""
    con = open_read_only(db_path)
    try:
        games = read_games(con)
        long = pd.read_sql("SELECT * FROM elo_long ORDER BY match_id, result DESC", con)
        players = pd.read_sql("SELECT * FROM players", con)
        year = int(games["file_year"].max())
        start = games.loc[games["file_year"] == year, "tourney_start"].min()
        calendar = build_calendar(con, year)
        finished = pd.read_sql("""
            SELECT m.match_id, e.last_match FROM matches m JOIN editions e ON e.tourney_id = m.tourney_id
        """, con).set_index("match_id")["last_match"]
        downloaded = con.execute("SELECT MAX(downloaded) FROM matches").fetchone()[0]
    finally:
        con.close()

    period = build_period(long, players, start, year).drop(columns=["source", "licence"])
    rankings, ranges = build_rankings(long, players, games)
    history = build_history(long, players, finished, until=downloaded)
    tables = {
        "elo_ranking": rankings,
        f"elo_season_{year}": period,
        f"tournaments_{year}": calendar,
    }
    for name, table in {**tables, "elo_sensitivity": ranges, "elo_history": history}.items():
        found = FORBIDDEN & set(table.columns)
        if found:
            raise ValueError(f"{name} has match-level columns: {sorted(found)}")

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.assign(source=CREDIT, licence=LICENCE).to_csv(folder / f"{name}.csv", index=False, encoding="utf-8")
    sensitivity = website_file(
        ranges, "Rank range across model variants",
        "low_5pct to high_95pct is a spread of ranks across 100 model variants. It is not a confidence interval.",
        long["tourney_start"].max())
    (folder / "elo_sensitivity.json").write_text(
        json.dumps(sensitivity, indent=2, ensure_ascii=False), encoding="utf-8")
    past = website_file(
        history, "Elo ranking at the end of each month",
        "Top 20 at each month end, counting only tournaments that had finished. Recalculated every week with the "
        "current data and method, so past values can change a little. Not the official ATP ranking.",
        history["as_of"].max())
    (folder / "elo_history.json").write_text(json.dumps(past, ensure_ascii=False), encoding="utf-8")
    summary = {"matches": len(games), "season": year, "latest_tournament_start": long["tourney_start"].max(),
               "downloaded": downloaded, "source": CREDIT, "licence": LICENCE,
               "note": "rank_low and rank_high are a spread across model variants, not a confidence interval"}
    (folder / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return folder


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python src/export.py path/to/database.db path/to/folder")
    print("saved in", export_all(sys.argv[1], sys.argv[2]))
