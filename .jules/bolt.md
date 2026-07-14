## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).

## 2026-07-14 - Optimize N+1 Query in Charge Session Detection
**Learning:** `detect_sessions` inside `dashboard/pages/laden.py` suffered from an N+1 query issue, executing separate queries to compute SOC, power history, and charging types for each detected charge session.
**Action:** Implemented a single bulk fetch for all required arrays per topic, applying `bisect` for fast slicing (`bisect_left` and `bisect_right`) and reverse-iteration for closest matching values, replacing repetitive DB calls with `O(log N)` memory lookups.
