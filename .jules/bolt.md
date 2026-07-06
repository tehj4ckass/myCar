## 2026-07-06 - Optimize N+1 Query in Trip Detection

**Learning:** The `detect_trips` function was executing 6-7 queries for every single trip boundary (odometer, SOC, position lat/lon, city location). Over 1000 trips, this resulted in an N+1 query issue that took over 120 seconds.
**Action:** Always prefer bulk fetching data by topic once and performing fast in-memory lookups (e.g., using `bisect` for binary search) over executing iterative database queries in a loop, particularly when analyzing high-volume time-series data. This reduces execution time substantially (to <0.2 seconds).
## YYYY-MM-DD - Optimize Debouncing for N+1 issues and auto-refreshes
**Learning:** Streamlit auto-refresh cycles (`st_autorefresh(interval=300_000)`) combined with heavy database computations during UI re-renders cause severe N+1 latency issues on data retrieval functions like `monthly_stats`, `history`, `detect_sessions`, `get_positions` and `detect_trips`.
**Action:** Always wrap data-fetching or processing functions in `@st.cache_data(ttl=2)` to debounce frequent queries during rapid UI interactions and autorefreshes, and refactor loop-based DB lookups using in-memory structures and `bisect` for `O(log N)` complexity.
