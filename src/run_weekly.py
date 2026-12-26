"""Run the whole weekly update with one command.

python src/run_weekly.py          the real update
python src/run_weekly.py --test   practice: no download, tennis.db stays as it is
"""
import argparse
import os
import sqlite3
import tempfile
from datetime import date
from pathlib import Path

from checks import check_clean, check_counts, check_seasons, open_read_only, season_changes
from clean import ROOT, clean_matches, download_date, read_raw, read_tournaments
from conditions import load_conditions
from court_pace import load_court_pace, update_court_pace
from download import update_raw
from editions import build_editions, check_editions, write_editions
from elo import write_elo
from export import export_all
from load import LIVE_DB, write_matches


def stop_if(problems):
    if problems:
        raise SystemExit("STOPPED, tennis.db was not changed:\n - " + "\n - ".join(problems))


def copy_database(source, target):
    old, new = open_read_only(source), sqlite3.connect(target)
    try:
        old.backup(new)
    finally:
        old.close()
        new.close()


def build(new_db, export_dir):
    """Build and check a new database, then export the results from it."""
    print("\n1. Clean")
    tournaments = read_tournaments()
    raw = read_raw()
    clean = clean_matches(raw, tournaments)
    editions = build_editions(raw, clean, tournaments)
    changes = season_changes(LIVE_DB, clean)
    stop_if(check_clean(clean) + check_editions(editions, clean)
            + check_seasons(changes, int(clean["file_year"].max())))

    print("\n2. Load and Elo (in a copy)")
    copy_database(LIVE_DB, new_db)
    write_matches(clean, tournaments, new_db, download_date())
    write_editions(editions, new_db)
    write_elo(new_db)
    load_court_pace(new_db)
    load_conditions(new_db)

    print("\n3. Checks")
    stop_if(check_counts(new_db, len(clean)))

    print("\n4. Export")
    print("saved in", export_all(new_db, export_dir))


def swap(new_db, live_db):
    """Put the new database in place and keep the old one as tennis_previous.db."""
    previous = live_db.with_name("tennis_previous.db")
    try:
        os.replace(live_db, previous)
    except PermissionError:
        raise SystemExit("STOPPED: tennis.db is open in another program. "
                         "Restart the notebook kernels and run this again.")
    try:
        os.replace(new_db, live_db)
    except OSError:
        os.replace(previous, live_db)  # put the old one back
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="practice run that changes nothing")
    if parser.parse_args().test:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "export"
            build(Path(tmp) / "test.db", folder)
            for path in sorted(folder.iterdir()):
                print("\n" + path.name + "\n" + "\n".join(path.read_text(encoding="utf-8").splitlines()[:4]))
        print("\nTEST OK: nothing was saved")
        return

    print("0. Download")
    update_raw(apply=True)
    try:
        update_court_pace()
    except Exception as error:  # the matches matter more: keep last week's pace values and go on
        print(f"WARNING: court pace was not updated, using the saved values. {error}")
    new_db = LIVE_DB.with_name("tennis_new.db")
    new_db.unlink(missing_ok=True)  # left over from a run that failed
    try:
        build(new_db, ROOT / "private" / "weekly" / date.today().isoformat())
        swap(new_db, LIVE_DB)
    finally:
        new_db.unlink(missing_ok=True)
    print("\nDONE: tennis.db is updated. Notebooks 04 and 07 still need to be run by hand.")


if __name__ == "__main__":
    main()
