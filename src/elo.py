"""Calculate the Elo ratings and ranking tables (same rules as notebook 05).

Order: run load.py first, then this file on the same COPY of the database.
Example:  python src/elo.py path/to/copy.db
"""
import sqlite3
import sys

import numpy as np
import pandas as pd

from load import require_copy

START, SCALE = 1450, 400
K_NEW, K_OLD, N_NEW = 40, 20, 30  # K is 40 for a player's first 30 matches, then 20
K_SURF = 10
FIRST_RANKING_YEAR = 2015
SOURCE = "Calculated from TennisMyLife match data"
LICENCE_MATCH = "Derived from TML data; non-commercial, see data/Sources.md"
LICENCE_AGGREGATE = "Derived aggregate; non-commercial, see data/Sources.md"


# ---------- 1. Ratings ----------

def read_games(con):
    return pd.read_sql("""
        SELECT match_id, file_year, tourney_start, winner_id, loser_id, surface
        FROM matches ORDER BY match_id
    """, con)


def run_elo(games, k_surf=K_SURF):
    """One row per match, with both players' ratings before and after.

    k_surf=10 gives Elo v2 (overall rating + surface offset). k_surf=0 gives Elo v1.
    """
    rating, offset, played, out = {}, {}, {}, []
    for r in games.itertuples(index=False):
        w, l, s = r.winner_id, r.loser_id, r.surface
        rw, rl = rating.get(w, START), rating.get(l, START)
        ow, ol = offset.get((w, s), 0.0), offset.get((l, s), 0.0)
        nw, nl = played.get(w, 0), played.get(l, 0)

        exp_w = 1 / (1 + 10 ** (((rl + ol) - (rw + ow)) / SCALE))
        surprise = 1 - exp_w
        kw = K_NEW if nw < N_NEW else K_OLD
        kl = K_NEW if nl < N_NEW else K_OLD

        rating[w], rating[l] = rw + kw * surprise, rl - kl * surprise
        offset[(w, s)], offset[(l, s)] = ow + k_surf * surprise, ol - k_surf * surprise
        played[w], played[l] = nw + 1, nl + 1
        out.append((r.match_id, r.file_year, r.tourney_start, w, l, s, rw, rl, rating[w], rating[l],
                    ow, ol, offset[(w, s)], offset[(l, s)], exp_w))
    return pd.DataFrame(out, columns=[
        "match_id", "file_year", "tourney_start", "winner_id", "loser_id", "surface",
        "r_w", "r_l", "r_w_after", "r_l_after", "o_w", "o_l", "o_w_after", "o_l_after", "exp_raw"])


def calibrate(res):
    """Fit one slope on 2005-2018 and return (slope, calibrated probabilities)."""
    x = np.log(res["exp_raw"] / (1 - res["exp_raw"])).to_numpy()
    train = res["file_year"].between(2005, 2018).to_numpy()
    slope = 1.0
    for _ in range(25):
        p = 1 / (1 + np.exp(-slope * x[train]))
        slope = slope - (x[train] * (1 - p)).sum() / (-(x[train] ** 2 * p * (1 - p)).sum())
    return slope, 1 / (1 + np.exp(-slope * x))


def to_long(res):
    """Turn one row per match into two rows: one for the winner, one for the loser."""
    names = ["match_id", "tourney_start", "player_id", "opponent_id", "surface", "elo_before", "elo_after",
             "surf_offset_before", "surf_offset_after", "expected_raw", "expected"]
    a = res[["match_id", "tourney_start", "winner_id", "loser_id", "surface",
             "r_w", "r_w_after", "o_w", "o_w_after", "exp_raw", "exp_cal"]].copy()
    b = res[["match_id", "tourney_start", "loser_id", "winner_id", "surface",
             "r_l", "r_l_after", "o_l", "o_l_after", "exp_raw", "exp_cal"]].copy()
    a.columns = names
    b.columns = names
    b["expected_raw"] = 1 - b["expected_raw"]
    b["expected"] = 1 - b["expected"]
    a["result"] = 1
    b["result"] = 0
    return pd.concat([a, b]).sort_values(["match_id", "result"], ascending=[True, False]).reset_index(drop=True)


def build_v1(games):
    res = run_elo(games, k_surf=0)
    res["exp_cal"] = res["exp_raw"]  # v1 is not calibrated
    long = to_long(res)[["match_id", "tourney_start", "player_id", "opponent_id",
                         "elo_before", "elo_after", "expected", "result"]]
    return long.assign(source=SOURCE, licence=LICENCE_MATCH, method=(
        "Elo v1: start 1450, K=40 first 30 matches then 20, scale 400, overall rating"))


def build_v2(games):
    res = run_elo(games)
    slope, res["exp_cal"] = calibrate(res)
    return to_long(res).assign(source=SOURCE, licence=LICENCE_MATCH, method=(
        "Elo v2: overall rating + surface offset (k_surf=10), start 1450, K=40 first 30 matches then 20, "
        f"scale 400; probabilities calibrated with slope {slope:.3f} fitted on 2005-2018"))


def build_players(con):
    """One row per player, with the most recent spelling of the name."""
    n = pd.read_sql("""
        SELECT winner_id AS player_id, winner_name AS name, match_id FROM matches
        UNION ALL
        SELECT loser_id, loser_name, match_id FROM matches
    """, con)
    players = n.sort_values("match_id").drop_duplicates("player_id", keep="last")[["player_id", "name"]]
    return players.assign(source="TennisMyLife match files (names as given)", licence=LICENCE_MATCH)


# ---------- 2. Rankings ----------

def days_before(date, days):
    return (pd.Timestamp(date) - pd.Timedelta(days=days)).strftime("%Y-%m-%d")


def ranking(long, players, as_of, surface=None, min_matches=15, min_recent=15,
            min_surface=20, max_gap_days=182, top=20):
    """Ranking on a date. Without a surface it uses the overall rating only."""
    upto = long[long["tourney_start"] <= as_of]
    by_player = upto.groupby("player_id")
    d = by_player.agg(overall=("elo_after", "last"), matches_total=("match_id", "size"),
                      last_start=("tourney_start", "max"))
    recent = upto[upto["tourney_start"] > days_before(as_of, 364)]
    d["matches_52w"] = recent.groupby("player_id").size().reindex(d.index).fillna(0).astype(int)
    d["offset"], d["surface_matches"] = 0.0, 0
    if surface:
        on_surface = upto[upto["surface"] == surface].groupby("player_id")
        d["offset"] = on_surface["surf_offset_after"].last().reindex(d.index).fillna(0.0)
        d["surface_matches"] = on_surface.size().reindex(d.index).fillna(0).astype(int)
        d = d[d["surface_matches"] >= min_surface]

    d = d[(d["matches_total"] >= min_matches) & (d["matches_52w"] >= min_recent)
          & (d["last_start"] >= days_before(as_of, max_gap_days))].copy()
    d["rating"] = d["overall"] + d["offset"]
    d = d.sort_values("rating", ascending=False).head(top).reset_index()
    d["name"] = d["player_id"].map(players.set_index("player_id")["name"])
    d["rank"] = range(1, len(d) + 1)
    d["note"] = np.where(d["matches_total"] < 30, "provisional", "") if not surface else ""
    return d


def build_snapshots(long, players):
    """Past rankings per season and surface, plus the latest date."""
    latest = long["tourney_start"].max()
    wanted = []
    for year in range(FIRST_RANKING_YEAR, int(latest[:4]) + 1):
        wanted += [(f"{year}-12-22", "Overall"), (f"{year}-12-22", "Hard"),
                   (f"{year}-06-15", "Clay"), (f"{year}-07-20", "Grass")]
    wanted = [(day, s) for day, s in wanted if day <= latest]
    for pair in [(latest, "Overall"), (latest, "Hard")]:
        if pair not in wanted:
            wanted.append(pair)

    frames = []
    for as_of, surface in wanted:
        is_overall = surface == "Overall"
        d = ranking(long, players, as_of, None if is_overall else surface)
        frames.append(pd.DataFrame({
            "as_of": as_of, "surface": surface, "rank": d["rank"], "name": d["name"],
            "rating": d["rating"].round(), "overall_rating": d["overall"].round(),
            "surface_offset": np.nan if is_overall else d["offset"].round(),
            "matches_52w": d["matches_52w"],
            "surface_matches": np.nan if is_overall else d["surface_matches"], "note": d["note"]}))
    return pd.concat(frames, ignore_index=True).assign(
        source=SOURCE, licence=LICENCE_AGGREGATE,
        method=("Elo v2 (overall rating + surface offset, calibrated). Eligibility: at least 15 matches in total and "
                "15 in the last 52 weeks, last tournament within 182 days; surface lists need 20 surface matches. "
                "Latest-date rows include tournaments in progress."),
        computed_on=pd.Timestamp.today().strftime("%Y-%m-%d"))


def build_period(long, players, start, year, min_in_period=10, top=15):
    """How ratings moved in one season, from its first tournament to the latest date."""
    latest = long["tourney_start"].max()
    inside = long[long["tourney_start"] >= start]
    before = long[long["tourney_start"] < start].groupby("player_id")["elo_after"].last()
    g = inside.groupby("player_id").agg(elo_end=("elo_after", "last"), peak=("elo_after", "max"),
                                        matches_in_period=("match_id", "count"),
                                        last_start=("tourney_start", "max"))
    g["elo_start"] = before.reindex(g.index)
    g["change"] = g["elo_end"] - g["elo_start"]
    total = long.groupby("player_id").size().reindex(g.index)
    g = g[(total >= 15) & (g["matches_in_period"] >= min_in_period)
          & (g["last_start"] >= days_before(latest, 182))]
    g = g.sort_values("elo_end", ascending=False).head(top).join(players.set_index("player_id")["name"])
    g.insert(0, "rank", range(1, len(g) + 1))
    g = g[["rank", "name", "elo_start", "elo_end", "change", "peak", "matches_in_period"]].round(0)
    return g.assign(
        as_of=latest, source=SOURCE, licence=LICENCE_AGGREGATE,
        method=("Elo v2 overall rating (surface offsets not included). Eligibility: at least 15 matches in total, "
                f"{min_in_period} in {year}, last tournament within 182 days. "
                "Latest date includes tournaments in progress."),
        computed_on=pd.Timestamp.today().strftime("%Y-%m-%d"))


def build_history(long, players, finished, until, first_year=FIRST_RANKING_YEAR):
    """Top 20 at the end of every month.

    finished gives the last match date of each match's tournament (index: match_id).
    A tournament counts only from the month in which it ended, so no month uses later results.
    """
    ended = long["match_id"].map(finished)
    if ended.isna().any():
        raise ValueError("Some matches have no tournament end date")
    frames = []
    for month_end in pd.date_range(f"{first_year}-01-31", until, freq="ME").strftime("%Y-%m-%d"):
        d = ranking(long[ended <= month_end], players, month_end)
        frames.append(pd.DataFrame({
            "as_of": month_end, "rank": d["rank"], "player_id": d["player_id"], "name": d["name"],
            "elo": d["rating"].round().astype(int), "matches_52w": d["matches_52w"],
            "matches_total": d["matches_total"], "last_start": d["last_start"], "note": d["note"]}))
    return pd.concat(frames, ignore_index=True)


def rank_range(games, top_players, runs=100, seed=2026):
    """Spread of each rank across model variants. This is NOT a confidence interval.

    Each run changes the Elo settings a little and leaves out about 5% of the matches.
    """
    n = len(games)
    codes, ids = pd.factorize(pd.concat([games["winner_id"], games["loser_id"]], ignore_index=True))
    winners, losers = codes[:n].tolist(), codes[n:].tolist()
    surfaces = pd.factorize(games["surface"])[0].tolist()
    pool = top_players["player_id"].tolist()
    rng = np.random.default_rng(seed)
    ranks = []
    for _ in range(runs):
        k_new, k_old = int(rng.choice([30, 40, 50])), int(rng.choice([15, 20, 25]))
        k_surf, scale = int(rng.choice([5, 10, 15])), int(rng.choice([350, 400, 450]))
        rating, played, offset = [float(START)] * len(ids), [0] * len(ids), {}
        for i in np.flatnonzero(rng.random(n) < 0.95).tolist():
            w, l, s = winners[i], losers[i], surfaces[i]
            ow, ol = offset.get((w, s), 0.0), offset.get((l, s), 0.0)
            rw, rl = rating[w], rating[l]
            surprise = 1 - 1 / (1 + 10 ** (((rl + ol) - (rw + ow)) / scale))
            rating[w] = rw + (k_new if played[w] < N_NEW else k_old) * surprise
            rating[l] = rl - (k_new if played[l] < N_NEW else k_old) * surprise
            offset[(w, s)], offset[(l, s)] = ow + k_surf * surprise, ol - k_surf * surprise
            played[w] += 1
            played[l] += 1
        ranks.append(pd.Series(rating, index=ids).reindex(pool).rank(ascending=False, method="min"))
    r = pd.DataFrame(ranks)
    return pd.DataFrame({
        "name": top_players["name"].values, "base_rank": top_players["rank"].values,
        "median_rank": r.median().values, "low_5pct": r.quantile(0.05).values,
        "high_95pct": r.quantile(0.95).values,
        "share_in_top10_%": (100 * (r <= 10).mean()).round(0).values}, index=pool)


# ---------- 3. Save ----------

def write_elo(db_path):
    """Replace the Elo and ranking tables in a copy of the database."""
    con = sqlite3.connect(require_copy(db_path))
    try:
        games = read_games(con)
        players = build_players(con)
        v2 = build_v2(games)
        year = int(games["file_year"].max())
        start = games.loc[games["file_year"] == year, "tourney_start"].min()
        tables = {
            "players": players,
            "elo_long_v1": build_v1(games),
            "elo_long": v2,
            "elo_ranking_snapshots": build_snapshots(v2, players),
            f"elo_period_{year}": build_period(v2, players, start, year),
        }
        for name, table in tables.items():
            table.to_sql(name, con, if_exists="replace", index=False)
            print(f"{name}: {len(table)} rows")
        con.execute("CREATE INDEX IF NOT EXISTS idx_elo_long_player ON elo_long(player_id, match_id)")
        con.commit()
    finally:
        con.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python src/elo.py path/to/copy.db")
    write_elo(sys.argv[1])
