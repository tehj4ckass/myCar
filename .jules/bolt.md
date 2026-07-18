## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).

## 2026-07-18 - Eliminated N+1 query bottleneck in detect_sessions
**Learning:** In standard application backends, ORMs often cause N+1 query problems. However, here, manual point-in-time database queries executed inside a loop over time-series data caused severe N+1 scaling problems (`detect_sessions` was executing 4 SQL queries per state transition).
**Action:** When calculating point-in-time state from multiple time-series metrics over known intervals, pre-fetch all needed time-series data into sorted memory lists, and replace point-in-time database queries with `bisect` over those memory lists. This reduces query counts from O(N) to exactly 1 per request.
