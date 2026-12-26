# CloseCallData

Repository: `closecalldata`.

A relational database of ATP tournament conditions (altitude, weather, ball, estimated court speed, player workload) joined with match results, to study how players perform under different conditions.

This is a descriptive analysis, not a betting or forecasting project. It starts with the Grand Slams, the Masters 1000 events and the ATP Finals, active players only, and is built in Python and SQL as a learning project.

[Versión en español](README.es.md)

## What it is

A database of the **conditions at each ATP tournament** (altitude, weather, ball, estimated court speed, match load and travel for players) combined with match results, to analyse:

- what the conditions at each tournament are like and how they have changed year to year;
- how each player performs above or below expectation depending on the conditions;
- how each player arrives at a tournament (recent form on the surface).

## Status

Updated on 26/12/2026.

- **Database:** 71,561 ATP main-draw singles matches, 2000-2026 (TML files downloaded on 26/12/2026). All tour-level events in scope are included, not only the 14 biggest ones.
- **Weekly update:** one command, `python src/run_weekly.py`, downloads the data, cleans it, recalculates the Elo ratings, runs the checks and replaces the database. The analysis tables and charts are still updated by running the notebooks by hand.
- **Editions table:** one row per tournament and year (1,734 editions), divided into three phases that say when each one joins the analysis: phase 1, Grand Slams, Masters 1000 and ATP Finals (369); phase 2, ATP 500 (304); phase 3, ATP 250 (1,061).
- **Analysis:** serve advantage and altitude cover the 14 events listed under Scope, and weather covers the 12 outdoor ones. Aces and serve points won above expectation now cover the whole tour since 2015 (69 events with at least 100 matches), with venues, altitude and weather for the ATP 500 (phase 2) and ATP 250 (phase 3) events too (`src/tour_aces.py`, `src/conditions.py`).
- **Court pace:** third-party values from courtspeed.com, marked "Educational use only". The table is private and is not published here.
- **Website:** a separate project that runs only on a local computer. It is not published. TML's permission covers X and GitHub only, so a public website needs their confirmation first.

## Scope

- ATP men's singles, main draw only.
- Excluded: Challenger, Futures / ITF, qualifying, WTA, doubles, Davis Cup, team events (United Cup, Laver Cup, ATP Cup), the Next Gen Finals and the Olympics.
- The database keeps all ATP tour-level main-draw matches (needed to compute Elo ratings). Analysis and publications start with the 4 Grand Slams, the 9 Masters 1000 events and the ATP Finals (14 events).
- Active players only in what is published (at least one main-draw match in the last 52 weeks).
- Matches from 2000 (needed to compute expected performance with Elo); conditions and player profiles from 2015.

## How it is analysed

1. **Tournament card:** altitude, weather per edition, ball and how serve-friendly the tournament is.
2. **Player profile by conditions:** performance above expectation, grouped by traits (fast or slow court, altitude, hot or cold).
3. **Recent form:** results against expectation over the most recent matches on the surface.

Results can be grouped by tournament, court conditions, season, surface or player.

**Statistical rules:** minimum number of matches per group, confidence intervals next to every figure, care with multiple comparisons, and the language of profiles rather than causes. "Not enough evidence" is a valid result.

## Methods (summary)

**Elo ratings.** Calculated from ATP tour-level main-draw results since 2000. They are this project's own ratings, not the official ATP ranking, and they are not predictions.

- Each player has an overall rating plus a surface offset (clay, hard, grass, carpet). The expected result of a match uses the sum of the two, and both are updated after each match.
- Start rating 1450; K = 40 for a player's first 30 matches and 20 afterwards; surface offsets use a smaller step. The probabilities are then calibrated with a single slope fitted on the earlier years.
- Evaluation uses a time split: parameters were chosen on 2005-2018 and checked on 2019-2026, with log loss, Brier score and calibration tables. Variants that did not help (tournament-level weights, inactivity effects, a capped upset term, other scale constants) were not adopted.
- Limits: only ATP main-draw matches are in the data, so a player's Challenger, qualifying, Davis Cup and Olympic results are not reflected; a player coming through the Challengers enters with no history.

**Elo ranking.** The first snapshot is dated 15/11/2026 and labelled "after the 2026 ATP Finals". A player is listed with at least 15 matches in total, at least 15 in the last 52 weeks and a last tournament no more than 182 days before the date. Each player's rank range comes from 100 model variants (5th to 95th percentile); it is a spread across variants, not a confidence interval. Elo ratings are ours, not the official ATP ranking, and not a prediction.

**Serve advantage by tournament.** For every service game, the number of service points the server should win is estimated from how that server and that returner perform at other events on the same surface and roof (within one year of the match, never using the event being measured). A tournament's value is how far servers beat or fall short of that expectation, in percentage points of service points, with a bootstrap interval over matches.

- It describes how serve-friendly a tournament is relative to the rest of the tour. It is not court speed on its own: surface, altitude, heat, ball and roof all push the number, and the data cannot separate them.
- The intervals treat matches as independent, so the real uncertainty is larger than shown.

**Recent form.** Tested as a predictor on top of the surface-adjusted Elo and found to add nothing out of sample, so it is not used to predict. It can still be shown as a descriptive view with an evidence label.

## Data and licences

| Data | Source | Licence / terms |
| --- | --- | --- |
| Matches and players | [TennisMyLife (TML) database](https://stats.tennismylife.org/tennis-match-database) | Non-commercial use only; commercial use needs TML's prior written permission. TML confirmed by email (2026-10-27) that aggregate statistics, charts and tables may be published on X and GitHub if the project stays non-commercial, the original CSV files and individual match records are not redistributed, and TML is credited. |
| Historical weather and altitude (model values at each venue's coordinates) | [Open-Meteo](https://open-meteo.com) | Free API for non-commercial use only; attribution required |
| Court pace | [courtspeed.com](https://courtspeed.com/) | Marked "Educational use only"; kept private, not redistributed |
| Venues and their coordinates, indoor or outdoor, notes (balls planned) | Collected by hand, each item with its source and date accessed | Own work |

Everything calculated from the match data (Elo, serve advantage, profiles) is treated as non-commercial. Only aggregate statistics are published. The raw files, the database and individual match records are not.

Attributions:

- Data source: TennisMyLife — https://stats.tennismylife.org. TennisMyLife describes its database as based on the work of Jeff Sackmann / Tennis Abstract (CC BY-NC-SA 4.0).
- Weather data by [Open-Meteo.com](https://open-meteo.com).
- Some venue coordinates © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL).

This project is not affiliated with the ATP, the ITF or any tournament.

## Structure

```
closecalldata/
├── data/
│   ├── raw/          # downloaded files, untouched (not published)
│   ├── own/          # my own tables: tournaments and venues (with source and date)
│   └── db/           # SQLite database (not published)
├── notebooks/        # SQL analysis, Elo, form and charts
├── charts/           # aggregate charts, added after review
├── docs/             # data guide (PDF)
├── src/              # weekly pipeline: python src/run_weekly.py
└── README.md
```

## Data model (summary)

Built so far: `matches`, `tournaments`, `players`, `editions` (one row per tournament and year), `elo_long`, and derived aggregate tables: `serve_advantage_by_year`, `serve_advantage_pooled`, `elo_ranking_snapshots` and `player_season_cards`. Conditions for the same 14 events: `event_venues` (with altitude), `edition_weather` (outdoor events) and `court_pace` (private). The [data guide](docs/CloseCallData-data-guide.pdf) describes every table.

Planned: `rankings`, `ball_notes`.

Every table includes `source` and `licence` columns, and tables of my own are kept separate from third-party data.

## Roadmap

1. Setup: repository, environment and data download. *(done)*
2. Matches and expected performance (Elo) in SQLite. *(done)*
3. Venues, altitude, weather and serve advantage for the 14 tournaments. *(done; balls pending)*
4. Profiles by conditions and recent form.
5. Website. *(local version only, in a separate project; not published)*
6. Extend the conditions and analysis to ATP 500 (phase 2) and then ATP 250 (phase 3). *(venues, altitude, weather and serve analysis done; court pace and balls pending)*

## Code licence

To be decided (for example MIT). No raw match data is published in this repository.

## Author

[hugomateos1](https://github.com/hugomateos1)