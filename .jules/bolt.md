## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).

## 2026-07-10 - Optimize N+1 Query in Charging Session Detection

**Learning:** Similar to the trip detection logic, the `detect_sessions` function in `dashboard/pages/laden.py` was executing individual database queries inside a loop for every detected charging session (fetching SOC, power, and charging type). When calculating historical statistics, this N+1 query pattern creates significant performance overhead.
**Action:** Implemented a bulk-fetch strategy for time-series data related to charging. By retrieving the necessary payloads into memory and using `bisect` for fast O(log N) binary search lookups, we eliminate the N+1 database queries. This keeps dashboard re-renders snappy when a large historical dataset is present.
