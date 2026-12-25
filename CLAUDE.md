# CloseCallData: data and Elo project
- Purpose: descriptive ATP men's singles database (TML data, non-commercial) and own Elo ratings. No betting, no forecasts for now.
- Scope: all ATP tour-level main-draw singles events, in phases (Slams, Masters and ATP Finals, then 500, then 250). Elo uses all tour-level matches since 2000. Excluded: Challenger, Futures, qualifying, WTA, doubles, Davis Cup, Olympics and other team events, walkovers, defaults.
- Pipeline: raw TML files (data/raw, ignored) -> notebook 03 clean + load -> tennis.db (ignored) -> notebook 05 Elo -> saved aggregate results in private/ (ignored) -> charts and exports. Rerun 05 whenever 03 is rerun; the distinct match counts of matches, elo_long and elo_long_v1 must be equal (the two Elo tables have two rows per match).
- Rules: aggregates only; credit TML on everything public; non-commercial; no raw data, matches table or match-level Elo in any public file; every table has source and licence columns; own data kept separate from third-party data. No public website until TML confirms it is covered.
- Credit line: Data source: TennisMyLife — https://stats.tennismylife.org
- Git: never `git add .`; add files by name; check `git diff --cached --stat`; no push without the owner's OK.
- Honest statistics: minimum matches, intervals, multiple comparisons, profiles not causes, "not enough evidence" is valid. Rank range is a spread across model variants, not a confidence interval.
- Do not invent column names; check the data dictionary and the database.
