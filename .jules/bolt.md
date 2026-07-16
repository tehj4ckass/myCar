## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).
## 2026-07-16 - Optimize N+1 Query in Charging Sessions
**Learning:** The `detect_sessions` function was executing 3 database queries (SOC, Power, Type) for every single charging session boundary. Over hundreds of charging sessions, this resulted in an N+1 query issue, increasing UI loading time linearly.
**Action:** Replicate the earlier 'detect_trips' learning: always prefer bulk fetching data by topic once and performing fast in-memory lookups (using `bisect` for O(log N) binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data.
