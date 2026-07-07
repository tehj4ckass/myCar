## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).

## YYYY-MM-DD - Optimize N+1 Query in Charging Session Detection
**Learning:** Similar to the trip detection issue, the `detect_sessions` function in `dashboard/pages/laden.py` was executing multiple iterative SQL queries per session (fetching power, type, and level data). This N+1 query pattern degraded performance.
**Action:** Replaced iterative queries with a bulk-fetch approach, reading all relevant telemetry data once and using Python's `bisect` for fast O(log N) in-memory lookups, dramatically improving execution speed.
