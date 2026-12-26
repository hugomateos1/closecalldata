"""Aces per set and serve points won at every ATP tour event, compared with what the
same players usually do, and how that relates to altitude and weather.

python src/tour_aces.py    reads tennis.db without changing it and saves four files

  private/tour_aces.csv           one row per event and surface (at least 100 matches)
  private/tour_aces_by_year.csv   one row per event and year (at least 20 matches)
  private/tournaments_aces_by_year.json   the same, in the format of the website
  private/tour_conditions.csv     links with altitude and weather, one row per test

Same method as notebook 04 (aces above expectation), extended from 14 events to the whole
tour. The charts are in notebook 07. Run src/conditions.py first.
"""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from export import website_file

ROOT = Path(__file__).resolve().parent.parent
FIRST_YEAR = 2015
K = 500                # pulls players with few serve points towards the average
MIN_MATCHES = 100      # for an event to be in the table
MIN_EDITION = 20       # matches, for one edition to be used with its weather
MIN_EDITIONS = 5       # editions at the same venue, as in notebook 04
ROUNDS = 4000          # bootstrap repetitions
CONDITIONS = ["surface", "indoor"]
# what we measure: column, divided by, scale
MEASURES = {"ace": ("sets", 1), "sv_won": ("svpt", 100)}
SOURCE = "Calculated from TennisMyLife match data"
LICENCE = "Derived aggregate; non-commercial, see data/Sources.md"


def three_year_sums(df, keys, value):
    """Serve points and the value per group, adding the years before and after."""
    by_year = df.groupby(keys + ["file_year"], as_index=False)[["svpt", value]].sum()
    shifted = [by_year.assign(file_year=by_year["file_year"] + d) for d in (-1, 0, 1)]
    return pd.concat(shifted).groupby(keys + ["file_year"], as_index=False)[["svpt", value]].sum()


def elsewhere(target, obs, keys, value):
    """Serve points and the value of the same group at OTHER events (same surface and roof)."""
    everywhere = target.merge(three_year_sums(obs, keys, value), on=keys + ["file_year"],
                              how="left", suffixes=("", "_sum"))
    here = target.merge(three_year_sums(obs, keys + ["event_no"], value), on=keys + ["event_no", "file_year"],
                        how="left", suffixes=("", "_sum"))
    points = everywhere["svpt_sum"].fillna(0) - here["svpt_sum"].fillna(0)
    total = everywhere[value + "_sum"].fillna(0) - here[value + "_sum"].fillna(0)
    return points.to_numpy(), total.to_numpy()


def add_excess(obs, value):
    """The value above what we expect from the two players, for each server in each match."""
    t = obs[obs["file_year"] >= FIRST_YEAR].reset_index(drop=True)
    points, total = elsewhere(t, obs, CONDITIONS, value)
    known = points > 0     # a surface with only one event in those years has nothing to compare with
    t, points, total = t[known].reset_index(drop=True), points[known], total[known]
    average = total / points
    expected = average.copy()
    for player in ("server_id", "returner_id"):
        points, total = elsewhere(t, obs, CONDITIONS + [player], value)
        expected += (total - average * points) / (points + K)
    t[value + "_excess"] = t[value] - np.clip(expected, 0, 1) * t["svpt"]
    return t


def by_match(con):
    """One row per match with sets, serve points, aces and points won, and the excess of both."""
    obs = pd.read_sql("""SELECT match_id, file_year, event_no, surface, indoor,
                                server_id, returner_id, svpt, sv_won, ace FROM serve_obs""", con)
    t = add_excess(obs, "ace")
    t["sv_won_excess"] = add_excess(obs, "sv_won")["sv_won_excess"]    # same rows, same order
    m = t.groupby(["match_id", "event_no", "file_year"], as_index=False).agg(
        players=("svpt", "size"), svpt=("svpt", "sum"), ace=("ace", "sum"), sv_won=("sv_won", "sum"),
        ace_excess=("ace_excess", "sum"), sv_won_excess=("sv_won_excess", "sum"))
    score = pd.read_sql("SELECT match_id, score FROM matches", con)
    score["sets"] = score["score"].astype(str).str.count(r"\d+-\d+")
    m = m[m["players"] == 2].merge(score[["match_id", "sets"]], on="match_id")
    return m[m["sets"] > 0]


def add_conditions(editions, con):
    """Venue, altitude and weather of every edition that has them."""
    venues = pd.concat([pd.read_sql("SELECT * FROM event_venues", con),
                        pd.read_csv(ROOT / "private" / "event_venues_500.csv").assign(level="500"),
                        pd.read_csv(ROOT / "private" / "event_venues_250.csv").assign(level="250")])
    both = editions.merge(venues[["tournament", "year_from", "year_to", "years", "venue", "altitude_m", "level"]],
                          left_on="name", right_on="tournament", suffixes=("", "_venue"))
    year = both["file_year"]
    right_years = year.between(both["year_from"], both["year_to"]) & (
        (both["years"] == "all") | ((both["years"] == "odd") == (year % 2 == 1)))
    right_level = both["level_venue"].isna() | (both["level_venue"] == both["level"])
    both = both[right_years & right_level]
    weather = pd.concat([pd.read_sql("SELECT * FROM edition_weather", con),
                         pd.read_csv(ROOT / "private" / "edition_weather_500.csv"),
                         pd.read_csv(ROOT / "private" / "edition_weather_250.csv")])
    out = editions.merge(both[["event_no", "file_year", "venue", "altitude_m"]],
                         on=["event_no", "file_year"], how="left", validate="one_to_one")
    return out.merge(weather[["name", "file_year", "temp_c", "humidity_pct", "wind_kmh"]],
                     on=["name", "file_year"], how="left", validate="one_to_one")


def event_table(d, seed=1):
    """One row per event and surface. The range comes from resampling whole editions,
    because all the matches of one week share the same conditions."""
    rng = np.random.default_rng(seed)
    rows = []
    for (name, surface, roof), g in d.groupby(["name", "surface", "indoor_outdoor"]):
        if len(g) < MIN_MATCHES:
            continue
        row = {"name": name, "surface": surface, "indoor_outdoor": roof,
               "level": g.sort_values("file_year")["level"].iloc[-1],
               "first_year": g["file_year"].min(), "last_year": g["file_year"].max(),
               "editions": g["file_year"].nunique(), "matches": len(g), "sets": g["sets"].sum(),
               "altitude_m": g["altitude_m"].mean()}
        e = g.groupby("file_year")[["ace_excess", "sv_won_excess", "sets", "svpt"]].sum()
        pick = rng.integers(0, len(e), (ROUNDS, len(e)))
        for value, (unit, scale) in MEASURES.items():
            top, bottom = e[value + "_excess"].to_numpy(float), e[unit].to_numpy(float)
            low, high = np.percentile(scale * top[pick].sum(axis=1) / bottom[pick].sum(axis=1), [2.5, 97.5])
            names = {"ace": ("aces_per_set", "ace_excess_per_set", "ci_low", "ci_high"),
                     "sv_won": ("serve_pct", "serve_excess_pp", "serve_ci_low", "serve_ci_high")}[value]
            row.update(zip(names, (scale * g[value].sum() / g[unit].sum(), scale * top.sum() / bottom.sum(), low, high)))
        rows.append(row)
    return pd.DataFrame(rows).sort_values("ace_excess_per_set", ascending=False)


def year_table(d, seed=1):
    """One row per event and year. With a single edition the range can only come from
    resampling its matches, so it does not include what was special about that week."""
    rng = np.random.default_rng(seed)
    rows = []
    for (year, name), g in d.groupby(["file_year", "name"]):
        if len(g) < MIN_EDITION:
            continue
        excess, sets = g["ace_excess"].to_numpy(float), g["sets"].to_numpy(float)
        pick = rng.integers(0, len(g), (ROUNDS, len(g)))
        low, high = np.percentile(excess[pick].sum(axis=1) / sets[pick].sum(axis=1), [2.5, 97.5])
        first = g.iloc[0]
        rows.append({"name": name, "file_year": year, "level": first["level"], "surface": first["surface"],
                     "indoor_outdoor": first["indoor_outdoor"], "matches": len(g), "sets": g["sets"].sum(),
                     "aces_per_set": g["ace"].sum() / sets.sum(), "ace_excess_per_set": excess.sum() / sets.sum(),
                     "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows).round(2)


def slope(x, y, groups, seed=1):
    """Straight-line slope through the origin of deviations, resampling whole groups."""
    parts = pd.DataFrame({"g": groups, "xy": x * y, "xx": x * x}).groupby("g")[["xy", "xx"]].sum().to_numpy()
    pick = np.random.default_rng(seed).integers(0, len(parts), (ROUNDS, len(parts)))
    low, high = np.percentile(parts[pick, 0].sum(axis=1) / parts[pick, 1].sum(axis=1), [2.5, 97.5])
    return parts[:, 0].sum() / parts[:, 1].sum(), low, high, len(parts)


def weather_tests(d):
    """Is the serve worth more in the warmer (drier, less windy) years of the SAME event and venue?"""
    e = d.dropna(subset=["temp_c"]).groupby(["name", "venue", "phase", "file_year"], as_index=False).agg(
        n=("match_id", "size"), sets=("sets", "sum"), svpt=("svpt", "sum"), ace_excess=("ace_excess", "sum"),
        sv_won_excess=("sv_won_excess", "sum"), temp_c=("temp_c", "first"),
        humidity_pct=("humidity_pct", "first"), wind_kmh=("wind_kmh", "first"))
    e = e[e["n"] >= MIN_EDITION]
    place = [e["name"], e["venue"]]
    e = e[e.groupby(place)["n"].transform("size") >= MIN_EDITIONS].copy()
    rows = []
    for group, g in [("Slams and Masters", e[e["phase"] == 1]), ("ATP 500", e[e["phase"] == 2]),
                     ("ATP 250", e[e["phase"] == 3]), ("All", e)]:
        for value, (unit, scale) in MEASURES.items():
            y = scale * g[value + "_excess"] / g[unit]
            y = y - y.groupby([g["name"], g["venue"]]).transform("mean")
            for factor, step in (("temp_c", 10), ("humidity_pct", 10), ("wind_kmh", 10)):
                x = g[factor] - g.groupby(["name", "venue"])[factor].transform("mean")
                s, low, high, n = slope(x, y, g["name"])
                rows.append({"group": group, "measure": value, "factor": factor, "per": step, "slope": step * s,
                             "ci_low": step * low, "ci_high": step * high, "events": n, "editions": len(g)})
    return rows


def altitude_tests(table):
    """Is the serve worth more at higher events? Compared between events, so weaker evidence."""
    t = table.dropna(subset=["altitude_m"])
    rows = []
    groups = [("All events", t), ("Clay", t[t["surface"] == "Clay"]), ("Hard", t[t["surface"] == "Hard"]),
              ("Below 400 m", t[t["altitude_m"] < 400])]
    for group, g in groups:
        for value, column in (("ace", "ace_excess_per_set"), ("sv_won", "serve_excess_pp")):
            pick = np.random.default_rng(1).integers(0, len(g), (ROUNDS, len(g)))
            x, y = g["altitude_m"].to_numpy(float), g[column].to_numpy(float)
            xs, ys = x[pick] - x[pick].mean(axis=1, keepdims=True), y[pick]
            low, high = np.percentile((xs * ys).sum(axis=1) / (xs * xs).sum(axis=1), [2.5, 97.5])
            s = np.polyfit(x, y, 1)[0]
            rows.append({"group": group, "measure": value, "factor": "altitude_m", "per": 1000, "slope": 1000 * s,
                         "ci_low": 1000 * low, "ci_high": 1000 * high, "events": len(g), "editions": np.nan})
    return rows


def main():
    con = sqlite3.connect((ROOT / "data" / "db" / "tennis.db").as_uri() + "?mode=ro", uri=True)
    try:
        editions = pd.read_sql("""SELECT event_no, year AS file_year, name, level, phase, surface, indoor_outdoor
                                  FROM editions WHERE year >= ?""", con, params=[FIRST_YEAR])
        d = by_match(con).merge(add_conditions(editions, con), on=["event_no", "file_year"], validate="many_to_one")
    finally:
        con.close()
    table = event_table(d)
    years = year_table(d)
    note = ("Aces per set of both players, and the difference with what the same players hit at other events on the same surface "
            "and roof within one year. At least 20 matches. ci_low and ci_high: 95% range, resampling matches. "
            "The latest year can change a little when the next season is added.")
    site = website_file(years, "Aces per set by tournament and year", note, pd.Timestamp.today().strftime("%Y-%m-%d"))
    path = ROOT / "private" / "tournaments_aces_by_year.json"
    path.write_text(json.dumps(site, ensure_ascii=False, indent=1), encoding="utf-8")
    years = years.assign(source=SOURCE, licence=LICENCE, method=note)
    tests = pd.DataFrame(altitude_tests(table) + weather_tests(d))
    table = table.assign(source=SOURCE + "; altitude by Open-Meteo.com (CC BY 4.0)", licence=LICENCE, method=(
        "Aces per set (both players) and share of serve points won, minus what is expected from the same players at other "
        "events on the same surface and roof within one year (shrinkage k=500). Retired matches excluded. "
        "Ranges: 95% bootstrap over editions."))
    tests = tests.assign(source=SOURCE + "; altitude and weather by Open-Meteo.com (CC BY 4.0)", licence=LICENCE, method=(
        "Slope of aces per set or serve points won (pp) above expectation. Weather: change between years of the same event and "
        "venue. Altitude: between events. Ranges: 95% bootstrap over events. Links, not causes; not corrected for the number of tests."))
    for name, out in (("tour_aces", table), ("tour_aces_by_year", years), ("tour_conditions", tests)):
        out.round(4).to_csv(ROOT / "private" / f"{name}.csv", index=False, encoding="utf-8")
        print(f"{name}: {len(out)} rows saved in private/{name}.csv")
    return table, years, tests


if __name__ == "__main__":
    main()
