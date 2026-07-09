## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).
## 2026-07-09 - Optimize N+1 Query in Charge Session Detection

**Learning:** Extracting detailed information (like SOC, power, and charging type) within time-series intervals by running multiple sequential database queries inside a loop creates severe N+1 performance bottlenecks (O(S * N_queries)).
**Action:** Bulk-fetch time-series topics into lists of sorted timestamps and values prior to processing the intervals, then use `bisect` for highly efficient O(log N) in-memory lookups. This dramatically speeds up interval data extraction compared to SQL `conn.execute` in loops.
