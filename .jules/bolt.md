## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).

## 2024-07-11 - Optimize N+1 Query in Session Detection
**Learning:** The `detect_sessions` and `_build_session` functions in `dashboard/pages/laden.py` were executing 3 separate DB queries per session to fetch SOC, power, and type, resulting in an N+1 query issue for charging sessions.
**Action:** Replaced iterative queries with an upfront bulk-fetch of relevant topics, combined with `bisect` for fast O(log N) binary search lookup. Always prefer loading time-series data once and querying it in-memory over repetitive database accesses.
