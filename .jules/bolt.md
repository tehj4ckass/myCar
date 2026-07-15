## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).

## 2026-07-15 - Optimize N+1 Query in Charge Session Detection

**Learning:** The `detect_sessions` function in `dashboard/pages/laden.py` was executing 3 SQL queries per detected charging session (`_build_session`) inside a loop over charging state data. This classic N+1 query problem significantly hurt execution time.
**Action:** Pre-fetch all necessary time-series data (State of Charge, Power, Charging Type) using `bisect` for fast O(log N) in-memory binary lookups instead of individual database queries for each charging session, similar to what was previously learned with `detect_trips`. Reduced execution time for 200 sessions from >10s to <0.01s. Be careful with truthiness checks replacing `NULL` checks when migrating string values to casted `REAL` in the DB response.
