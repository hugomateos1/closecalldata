"""Save the weekly results as small CSV files with aggregates only.

Example:  python src/export.py path/to/database.db path/to/folder
"""
import json
import sys
from pathlib import Path

import pandas as pd

from checks import open_read_only
from elo import build_period, rank_range, ranking, read_games

CREDIT = "Data source: TennisMyLife — https://stats.tennismylife.org"
LICENCE = "Derived aggregate; non-commercial, see data/Sources.md"

# Columns that would reveal single matches or match-level ratings
FORBIDDEN = {"match_id", "match_num", "winner_id", "loser_id", "winner_name", "loser_name", "opponent_id",
             "score", "round", "elo_before", "elo_after", "expected", "expected_raw",
             "surf_offset_before", "surf_offset_after"}


def build_rankings(long, players, games):
    """Latest top 20: overall (with rank range) and per surface."""
    latest = long["tourney_start"].max()
    frames = []
    for surface in [None, "Hard", "Clay", "Grass"]:
        d = ranking(long, players, latest, surface)
        table = pd.DataFrame({
            "as_of": latest, "ranking": surface or "Overall", "rank": d["rank"], "name": d["name"],
            "rating": d["rating"].round(), "matches_52w": d["matches_52w"],
            "last_tournament": d["last_start"], "note": d["note"]})
        if surface is None:
            r = rank_range(games, d)
            table["rank_low"], table["rank_high"] = r["low_5pct"].values, r["high_95pct"].values
        frames.append(table)
    return pd.concat(frames, ignore_index=True)


def build_calendar(con, year):
    """The season's tournaments in date order: one row per tournament, no results."""
    return pd.read_sql("""
        SELECT tourney_name AS tournament, tourney_level AS level, surface, indoor AS indoor_outdoor,
               MIN(date) AS first_match, MAX(date) AS last_match, COUNT(*) AS matches,
               MAX(round_order = 8) AS final_played
        FROM matches WHERE file_year = ?
        GROUP BY tourney_id ORDER BY tourney_start, tourney_id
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
        downloaded = con.execute("SELECT MAX(downloaded) FROM matches").fetchone()[0]
    finally:
        con.close()

    period = build_period(long, players, start, year).drop(columns=["source", "licence"])
    tables = {
        "elo_ranking": build_rankings(long, players, games),
        f"elo_season_{year}": period,
        f"tournaments_{year}": calendar,
    }
    for name, table in tables.items():
        found = FORBIDDEN & set(table.columns)
        if found:
            raise ValueError(f"{name} has match-level columns: {sorted(found)}")

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.assign(source=CREDIT, licence=LICENCE).to_csv(folder / f"{name}.csv", index=False, encoding="utf-8")
    summary = {"matches": len(games), "season": year, "latest_tournament_start": long["tourney_start"].max(),
               "downloaded": downloaded, "source": CREDIT, "licence": LICENCE,
               "note": "rank_low and rank_high are a spread across model variants, not a confidence interval"}
    (folder / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return folder


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python src/export.py path/to/database.db path/to/folder")
    print("saved in", export_all(sys.argv[1], sys.argv[2]))
