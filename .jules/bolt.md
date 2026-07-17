## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).

## YYYY-MM-DD - Optimize N+1 Query in Lade Session Detection

**Learning:** The `detect_sessions` function inside the Streamlit dashboard (`dashboard/pages/laden.py`) had a severe N+1 query issue. It iterated through charging states and individually queried SQLite for `drives/primary/level` (SoC), `charging/power`, and `charging/type` using raw `.fetchone()` and `.fetchall()` calls inside the loop. This created thousands of small slow queries per run.
**Action:** Always prefer fetching time-series topic streams once (bulk fetch) and performing fast in-memory binary searches (`bisect.bisect_right` or `bisect_left`) instead of querying the database individually within loops. Also, be sure to gracefully handle empty strings `''` by traversing backward from the bisect insertion index, effectively eliminating the N+1 overhead without sacrificing correctness.
