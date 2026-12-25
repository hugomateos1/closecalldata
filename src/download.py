"""Download the TML files and show what changed since the last time.

python src/download.py           look only: nothing in data/ changes
python src/download.py --apply   also archive the old files and save the new ones
"""
import argparse
import hashlib
import shutil
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

from checks import check_seasons
from clean import KNOWN_LEVELS, OWN_DIR, RAW_DIR

URL = "https://stats.tennismylife.org/data/{year}.csv"
FIRST_YEAR = 2000
KEY = ["tourney_id", "round", "winner_id", "loser_id"]


def fetch_year(year, folder):
    """Download one file. Return False if TML has not published that year (404)."""
    request = urllib.request.Request(URL.format(year=year), headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                (folder / f"{year}.csv").write_bytes(answer.read())
            return True
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return False
            if attempt == 2:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
        time.sleep(5)


def download_all(folder, today):
    """Download every season. In December it also looks for next year's file."""
    last = today.year + 1 if today.month == 12 else today.year
    for year in range(FIRST_YEAR, last + 1):
        if not fetch_year(year, folder):
            print(f"{year}.csv is not published")
        time.sleep(1)  # be polite to a free server


def yearly_files(folder):
    return {p.name: p for p in sorted(Path(folder).glob("[0-9][0-9][0-9][0-9].csv"))}


def read_text(path):
    """Read every value as text, so that comparisons are exact."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def compare_season(old, new):
    """Count matches added, removed and edited, and name the edited columns."""
    old, new = old.copy(), new.copy()
    for d in (old, new):
        d["copy_no"] = d.groupby(KEY).cumcount()  # tells repeated matches apart
    both = old.merge(new, on=KEY + ["copy_no"], how="outer", suffixes=("_old", "_new"), indicator=True)
    same_match = both[both["_merge"] == "both"]
    edited = pd.Series(False, index=same_match.index)
    columns = {}
    for col in [c for c in old.columns if c not in KEY + ["copy_no"]]:
        different = same_match[f"{col}_old"] != same_match[f"{col}_new"]
        if different.any():
            columns[col] = int(different.sum())
        edited |= different
    return {"added": int((both["_merge"] == "right_only").sum()),
            "removed": int((both["_merge"] == "left_only").sum()),
            "edited": int(edited.sum()), "columns": columns}


def compare_folders(old_dir, new_dir):
    """Print the changes per season. Return (changed file names, problems)."""
    old_files, new_files = yearly_files(old_dir), yearly_files(new_dir)
    changed, problems, counts = [], [], []
    expected = None
    if old_files:
        expected = list(read_text(list(old_files.values())[-1]).columns)

    for name in sorted(old_files.keys() | new_files.keys()):
        if name not in new_files:
            problems.append(f"{name} is missing from the download")
            continue
        new = read_text(new_files[name])
        if expected is not None and set(new.columns) != set(expected):
            problems.append(f"{name} has different columns: {sorted(set(new.columns) ^ set(expected))[:5]}")
            continue
        unknown = set(new["tourney_level"]) - KNOWN_LEVELS
        if unknown:
            problems.append(f"{name} has unknown tourney_level values: {sorted(unknown)}")

        n_old = 0
        if name not in old_files:
            changed.append(name)
            print(f"{name}: new file with {len(new)} rows")
        else:
            old = read_text(old_files[name])
            n_old = len(old)
            if old_files[name].read_bytes() != new_files[name].read_bytes():
                changed.append(name)
                c = compare_season(old, new)
                print(f"{name}: +{c['added']} added, -{c['removed']} removed, {c['edited']} edited {c['columns'] or ''}")
        counts.append((int(name[:4]), n_old, len(new)))

    table = pd.DataFrame(counts, columns=["file_year", "old", "new"])
    if len(table):
        table["change"] = table["new"] - table["old"]
        problems += check_seasons(table, current_year=int(table["file_year"].max()))
    return changed, problems


def save_hashes(raw_dir, own_dir, day):
    """Save a fingerprint of every raw file. clean.py takes the download date from here."""
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest().upper()}  {name}"
             for name, p in yearly_files(raw_dir).items()]
    path = Path(own_dir) / f"raw_file_hashes_{day}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def apply_download(new_dir, changed, raw_dir, own_dir, day):
    """Archive all the current files, then replace only the changed ones."""
    raw_dir = Path(raw_dir)
    if changed and yearly_files(raw_dir):
        archive = raw_dir / f"downloaded_{day}"  # same naming as before: the day it was archived
        number = 2
        while archive.exists():
            archive = raw_dir / f"downloaded_{day}_{number}"
            number += 1
        archive.mkdir()
        for name, path in yearly_files(raw_dir).items():
            shutil.copy2(path, archive / name)
        print("old files archived in", archive)
    for name in changed:
        shutil.copy2(Path(new_dir) / name, raw_dir / name)
    print("hashes saved in", save_hashes(raw_dir, own_dir, day))


def update_raw(apply):
    """Download, show the changes and, if apply is True, save the new files."""
    today = date.today()
    with tempfile.TemporaryDirectory() as tmp:
        new_dir = Path(tmp)
        print("downloading, about one minute...")
        download_all(new_dir, today)
        changed, problems = compare_folders(RAW_DIR, new_dir)
        print("files changed:", len(changed))
        if problems:
            raise SystemExit("STOPPED, nothing was saved:\n - " + "\n - ".join(problems))
        if not apply:
            print("Look only: nothing was saved. Use --apply to save.")
            return
        apply_download(new_dir, changed, RAW_DIR, OWN_DIR, today.isoformat())
        print("Remember to add a line about this download to data/Sources.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="save the new files in data/raw")
    update_raw(parser.parse_args().apply)
