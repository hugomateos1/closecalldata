# Data sources

Raw files are not published in this repository (see the source terms below).
This file records where each file came from so the work can be reproduced.

## TennisMyLife (TML) match database

- Source: https://stats.tennismylife.org/tennis-match-database
- Also on GitHub: https://github.com/Tennismylife/TML-Database
- Terms: non-commercial use only; commercial use needs prior written permission from TML. The MIT label that appeared on the website was an error and TML corrected it (confirmed by email, 2026-10-27).
- Permission confirmed by email (2026-10-27): aggregate statistics, charts and tables may be published on X and GitHub if the project stays non-commercial, original CSV files and individual match records are not redistributed, and TML is credited.
- Credit line: Data source: TennisMyLife — https://stats.tennismylife.org
- Based on Jeff Sackmann's tennis_atp (CC BY-NC-SA 4.0); data collected from the
  ATP website and other sources, according to TML.

| File | Downloaded | Notes |
| --- | --- | --- |
| 2024.csv | 2026-10-22 | 653,446 bytes. ATP main tour. Includes Davis Cup (tourney_level D), to be filtered out. |
| 2000.csv to 2026.csv | 2026-10-23 | ATP main tour yearly files, downloaded in one batch (2024.csv on 2026-10-22). 2026 is a partial season. |
| 2000.csv to 2026.csv (re-downloaded) | 2026-10-25 | Corrected versions after reporting issues to TML. TML replied by email (2026-10-25) that four issues were fixed: 2025 missing match numbers, 2026 US Open indoor value, 2026 Winston-Salem level, 2024 Doha and Los Cabos level. The email did not address the licence question. Previous versions kept locally in data/raw/before_tml_fix/ (not published). |
| 2000.csv to 2026.csv (refreshed) | 2026-11-09 | Re-downloaded before first publication. Previous versions kept locally in data/raw/downloaded_2026-10-25/ (not published). SHA256 hashes in data/own/raw_file_hashes_2026-10-28.txt. 2026 is a partial season; tournaments in progress are incomplete. |
| 2000.csv to 2026.csv (refreshed) | 2026-12-23 | Re-downloaded. 2026 now includes the ATP Finals (tourney_id 2026-605, 15 matches). Previous versions kept locally in data/raw/downloaded_2026-12-23/ (not published). SHA256 hashes in data/own/raw_file_hashes_2026-12-23.txt. TML quietly changed a few older rows: -1 in 2015, -2 in 2021, -1 in 2022. Database after the refresh: 71,561 matches. |
| 2000.csv to 2026.csv (refreshed) | 2026-12-25 | Re-downloaded with src/download.py. TML replaced most tournament start dates in tourney_date with match dates and updated player ages; the matches kept after cleaning are the same 71,561. The 2003 Costa do Sauipe final has a wrong date (2003-02-16) and is left without a date. Previous versions kept locally in data/raw/downloaded_2026-12-25/ (not published). SHA256 hashes in data/own/raw_file_hashes_2026-12-25.txt. |
| 2000.csv to 2026.csv (checked again) | 2026-12-26 | Weekly run of src/run_weekly.py. All files are identical to those of 2026-12-25 (same SHA256 hashes), so no earlier versions were archived. Hashes in data/own/raw_file_hashes_2026-12-26.txt. |

- Weather: Open-Meteo historical weather API (open-meteo.com, CC BY 4.0, non-commercial use), consulted 2026-11-07; model data at each venue's coordinates, used per edition of the outdoor events.
- Court pace: Court Pace Index values from courtspeed.com ("Educational use only"), the only source used, last consulted 2026-12-26 (107 values, 2012-2026). The table is kept private and is not redistributed. It replaces the values collected by hand from several articles.
- ATP 500 venues (data/own/venues_500.csv): own table, consulted 2026-12-26. Venues and coordinates come mainly from Wikipedia; nine rows also cite a tournament, city, tourism or press page. Each row lists its sources. Altitude and weather for these events: Open-Meteo, consulted 2026-12-26 (src/conditions.py), for the days actually played; Tokyo 2018 is left out because it was played indoors.
- ATP 250 venues (data/own/venues_250.csv): own table, 95 rows, consulted 2026-12-26. Venues come mainly from Wikipedia; coordinates from Wikipedia or, for 33 rows, from OpenStreetMap (© OpenStreetMap contributors, ODbL). Seven rows are marked doubtful, with the reason in the notes. Altitude and weather: Open-Meteo, consulted 2026-12-26, for the days actually played.
