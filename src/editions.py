"""Build the editions table: one row per tournament and year.

phase says when an edition joins the analysis:
  1 = Grand Slams, Masters and ATP Finals    2 = ATP 500    3 = ATP 250
It depends on the level that year, so Doha 2024 (250) is phase 3 and Doha 2025 (500) is phase 2.
matches.analysed is not changed: it still marks the original 14 events.
"""
import sqlite3

import pandas as pd

from load import require_copy

PHASE = {"G": 1, "M": 1, "F": 1, "500": 2, "250": 3}

# Different spellings or names of the same tournament in the TML files -> one name
SAME_NAME = {
    "''s-Hertogenbosch": "'s-Hertogenbosch",
    "Cabo San Lucas": "Los Cabos",
    "New York Open": "New York",
    "Oeiras": "Estoril",
    "Rio De Janeiro": "Rio de Janeiro",
    "Stuttgart Outdoor": "Stuttgart",
    "Winston Salem": "Winston-Salem",
}


def most_common(values):
    """The value that appears most often (empty values are ignored)."""
    counts = values.dropna().value_counts()
    return counts.index[0] if len(counts) else None


def final_status(raw, clean):
    """played, walkover or default (we exclude those), or not in the data yet."""
    played = set(clean.loc[clean["round"] == "F", "tourney_id"])
    listed = set(raw.loc[raw["round"] == "F", "tourney_id"])
    return lambda t: "played" if t in played else "walkover or default" if t in listed else "not in data"


def build_editions(raw, clean, tournaments):
    """Return one row per tourney_id, in date order."""
    groups = clean.groupby("tourney_id")
    e = groups.agg(event_no=("event_no", "first"), year=("file_year", "first"),
                   tml_name=("tourney_name", most_common), level=("tourney_level", most_common),
                   surface=("surface", most_common), indoor_outdoor=("indoor", most_common),
                   draw_size=("draw_size", most_common), first_match=("date", "min"),
                   last_match=("date", "max"), matches=("match_id", "size"))

    # Our own names for the 14 events, and one spelling for the rest
    own = tournaments.set_index("event_no")["name"]
    e["name"] = e["tml_name"].replace(SAME_NAME)
    big = e["level"].isin(["G", "M", "F"]) & e["event_no"].isin(own.index)
    e.loc[big, "name"] = e.loc[big, "event_no"].map(own)

    e["phase"] = e["level"].map(PHASE)
    e["draw_size"] = e["draw_size"].astype(int)
    e["final"] = e.index.map(final_status(raw, clean))

    # Say so when the TML rows of one edition do not agree
    notes = pd.Series("", index=e.index)
    for col in ["surface", "indoor", "draw_size"]:
        mixed = groups[col].nunique() > 1
        notes[mixed] += f"TML gives more than one {col}; the most common is used. "
    e["notes"] = notes.str.strip()

    e["source"] = "Built from TennisMyLife match files; name and phase are ours"
    e["licence"] = "Derived aggregate; non-commercial, see data/Sources.md"
    columns = ["tourney_id", "event_no", "year", "name", "tml_name", "level", "phase", "surface", "indoor_outdoor",
               "draw_size", "first_match", "last_match", "matches", "final", "notes", "source", "licence"]
    return e.reset_index().sort_values(["first_match", "tourney_id"])[columns].reset_index(drop=True)


def check_editions(editions, clean):
    """Return a list of problems. An empty list means the table is fine."""
    problems = []
    if editions["matches"].sum() != len(clean) or editions["tourney_id"].duplicated().any():
        problems.append("editions do not add up to the cleaned matches")
    for col in ["phase", "name", "surface", "indoor_outdoor", "first_match"]:
        bad = editions.loc[editions[col].isna(), "tourney_id"].tolist()
        if bad:
            problems.append(f"editions without {col}: {bad[:5]}")
    twice = editions[editions.duplicated(["name", "year"], keep=False)]
    if len(twice):
        problems.append(f"two editions with the same name and year: {twice['tourney_id'].tolist()[:6]}")
    return problems


def write_editions(editions, db_path):
    """Replace the editions table in a copy of the database."""
    e = editions.copy()
    for col in ["first_match", "last_match"]:
        e[col] = e[col].dt.strftime("%Y-%m-%d")
    con = sqlite3.connect(require_copy(db_path))
    try:
        e.to_sql("editions", con, if_exists="replace", index=False)
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_editions_id ON editions(tourney_id)")
        con.commit()
    finally:
        con.close()
    print(f"editions: {len(e)} rows")
