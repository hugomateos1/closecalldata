# CloseCallData: data and Elo project
- Purpose: descriptive ATP men's singles database (TML data, non-commercial) and own Elo ratings. No betting, no forecasts for now.
- Scope: all ATP tour-level main-draw singles events, in phases (Slams, Masters and ATP Finals, then 500, then 250). Elo uses all tour-level matches since 2000. Excluded: Challenger, Futures, qualifying, WTA, doubles, Davis Cup, Olympics and other team events, walkovers, defaults.
- Pipeline: `python src/run_weekly.py` does it all: download raw TML files (data/raw, ignored) -> clean -> load and Elo in a copy -> checks -> aggregate exports in private/weekly/ (ignored) -> replace tennis.db (ignored). `--test` is a practice run. Notebooks 04 and 07 (analysis tables and charts) are run by hand. The distinct match counts of matches, elo_long and elo_long_v1 must be equal (the two Elo tables have two rows per match).
- Rules: aggregates only; credit TML on everything public; non-commercial; no raw data, matches table or match-level Elo in any public file; every table has source and licence columns; own data kept separate from third-party data. No public website until TML confirms it is covered.
- Court pace: only from courtspeed.com (src/court_pace.py); the full table stays private. Report gaps, do not fill them.
- Credit line: Data source: TennisMyLife — https://stats.tennismylife.org
- Git: never `git add .`; add files by name; check `git diff --cached --stat`; no push without the owner's OK.
- Honest statistics: minimum matches, intervals, multiple comparisons, profiles not causes, "not enough evidence" is valid. Rank range is a spread across model variants, not a confidence interval.
- Do not invent column names; check the data dictionary and the database.
