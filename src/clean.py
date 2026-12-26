"""Read the raw TML files and clean them (the cleaning rules of the project).

This file only reads. It never writes to data/ or to the database.
Try it with:  python src/clean.py
"""
import hashlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OWN_DIR = ROOT / "data" / "own"

KNOWN_LEVELS = {"G", "M", "F", "500", "250", "A", "D", "O"}
KEEP_LEVEL_A = ["Doha", "Los Cabos"]  # tour events that TML once labelled "A"
ROUND_ORDER = {"R128": 1, "R64": 2, "R32": 3, "R16": 4, "RR": 5, "QF": 6, "SF": 7, "F": 8}

# Dates that are clearly wrong in the TML files: (tourney_id, round, wrong date).
# They are left empty. If TML corrects the value, the rule stops applying by itself.
WRONG_DATES = [("2003-533", "F", 20030216)]  # Costa do Sauipe: played in September


def read_raw(raw_dir=RAW_DIR):
    """Join all yearly files (2000.csv, 2001.csv, ...) into one table."""
    frames = []
    columns = None
    for path in sorted(Path(raw_dir).glob("[0-9][0-9][0-9][0-9].csv")):
        d = pd.read_csv(path)
        if columns is None:
            columns = set(d.columns)
        elif set(d.columns) != columns:
            raise ValueError(f"{path.name} has different columns: {sorted(set(d.columns) ^ columns)}")
        d["file_year"] = int(path.stem)
        frames.append(d)
    if not frames:
        raise FileNotFoundError(f"No yearly files found in {raw_dir}")
    return pd.concat(frames, ignore_index=True)


def read_tournaments(own_dir=OWN_DIR):
    """Read our own tournaments table (event_no must stay as text)."""
    return pd.read_csv(Path(own_dir) / "tournaments.csv", dtype={"event_no": str})


def download_date(raw_dir=RAW_DIR, own_dir=OWN_DIR):
    """Take the date from the latest hash file, after checking the hashes."""
    hash_files = sorted(Path(own_dir).glob("raw_file_hashes_*.txt"))
    if not hash_files:
        raise FileNotFoundError(f"No raw_file_hashes_*.txt in {own_dir}")
    latest = hash_files[-1]

    saved = {}
    for line in latest.read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            file_hash, name = line.split()
            saved[name] = file_hash.upper()

    current = {}
    for path in Path(raw_dir).glob("[0-9][0-9][0-9][0-9].csv"):
        current[path.name] = hashlib.sha256(path.read_bytes()).hexdigest().upper()

    if saved != current:
        names = sorted(n for n in saved.keys() | current.keys() if saved.get(n) != current.get(n))
        raise ValueError(f"Raw files do not match {latest.name}: {names}")
    return latest.stem.replace("raw_file_hashes_", "")


def clean_matches(raw, tournaments):
    """Return one clean row per match, in playing order, with a match_id."""
    unknown = set(raw["tourney_level"].dropna()) - KNOWN_LEVELS
    if unknown or raw["tourney_level"].isna().any():
        raise ValueError(f"Unknown or missing tourney_level: {sorted(unknown)}")

    # 1. Remove Davis Cup, Olympics, other team events, Next Gen, walkovers and defaults
    clean = raw[~raw["tourney_level"].isin(["D", "O"])]
    clean = clean[(clean["tourney_level"] != "A") | clean["tourney_name"].isin(KEEP_LEVEL_A)]
    clean = clean[~clean["score"].str.contains("W/O|DEF", na=False)].copy()

    # 2. Fix values and add columns
    clean["indoor"] = clean["indoor"].replace({"0": "O", 0: "O"})
    clean["date"] = pd.to_datetime(clean["tourney_date"].astype(str), format="%Y%m%d")
    for tourney_id, round_name, wrong in WRONG_DATES:
        bad = ((clean["tourney_id"] == tourney_id) & (clean["round"] == round_name)
               & (clean["tourney_date"] == wrong))
        clean.loc[bad, "date"] = pd.NaT
    clean["retired"] = clean["score"].str.contains("RET", na=False)
    clean["event_no"] = clean["tourney_id"].astype(str).str.split("-").str[1]
    clean["analysed"] = (clean["event_no"].isin(tournaments["event_no"])
                         & clean["tourney_level"].isin(["G", "M", "F"]))

    # 3. Remove rows that are identical apart from match_num
    clean = clean.drop_duplicates(subset=[c for c in clean.columns if c != "match_num"])

    # 4. Put matches in order. The Elo depends on this order.
    clean["round_order"] = clean["round"].map(ROUND_ORDER)
    clean["tourney_start"] = clean.groupby("tourney_id")["date"].transform("min")
    clean = clean.sort_values(
        ["tourney_start", "tourney_id", "round_order", "date", "match_num", "winner_id"]
    ).reset_index(drop=True)
    clean["match_id"] = clean.index + 1
    return clean


if __name__ == "__main__":
    raw = read_raw()
    clean = clean_matches(raw, read_tournaments())
    print("raw rows:", len(raw))
    print("clean matches:", len(clean))
    print("analysed matches:", int(clean["analysed"].sum()))
    print("download date:", download_date())
