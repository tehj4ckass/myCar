## 2026-07-06 - Optimize N+1 Query in Monthly Trip Energy Calculation
**Learning:** Calling SQLite for every item in a large loop (N+1 query problem) in `monthly_stats` degrades performance significantly, especially when iterating over tens of thousands of rows.
**Action:** Pre-fetch the necessary data (like SOC levels) into parallel lists and use `bisect.bisect_right()` for rapid `O(log N)` memory lookups instead of individual database queries.
