"""Write the clean matches and the tournaments table into a SQLite file.

Always work on a COPY of the database. This script refuses to write to tennis.db.
Example:  python src/load.py path/to/copy.db
"""
import sqlite3
import sys
from pathlib import Path

from clean import ROOT, clean_matches, download_date, read_raw, read_tournaments

LIVE_DB = ROOT / "data" / "db" / "tennis.db"


def require_copy(db_path):
    """Stop if the path is the real database or does not exist."""
    db_path = Path(db_path).resolve()
    if db_path == LIVE_DB.resolve():
        raise ValueError("Refusing to write to tennis.db. Use a copy.")
    if not db_path.exists():
        raise FileNotFoundError(f"Database copy not found: {db_path}")
    return db_path


def write_matches(clean, tournaments, db_path, downloaded):
    """Replace the matches and tournaments tables. Other tables are not touched."""
    db_path = require_copy(db_path)

    m = clean.copy()
    m["date"] = m["date"].dt.strftime("%Y-%m-%d")
    m["tourney_start"] = m["tourney_start"].dt.strftime("%Y-%m-%d")
    m["retired"] = m["retired"].astype(int)
    m["analysed"] = m["analysed"].astype(int)
    m["source"] = "TennisMyLife (stats.tennismylife.org)"
    m["licence"] = "Stated by source: non-commercial; see data/Sources.md"
    m["downloaded"] = downloaded

    t = tournaments.copy()
    t["licence"] = "Own table; surface and roof labels taken from TML files"

    con = sqlite3.connect(db_path)
    try:
        m.to_sql("matches", con, if_exists="replace", index=False)
        t.to_sql("tournaments", con, if_exists="replace", index=False)
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_matches_id ON matches(match_id)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_matches_event ON matches(event_no, file_year)")
        con.commit()
    finally:
        con.close()
    return len(m)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python src/load.py path/to/copy.db")
    tournaments = read_tournaments()
    clean = clean_matches(read_raw(), tournaments)
    rows = write_matches(clean, tournaments, sys.argv[1], download_date())
    print("rows written:", rows)
