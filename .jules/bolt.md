## 2026-07-20 - Optimize N+1 Query in Charge Session Detection

**Learning:** The `detect_sessions` function (specifically `_build_session`) was executing multiple database queries for every single charging session boundary to get the power and charge type. Over a large history of charging sessions, this resulted in an N+1 query issue that took around 5 seconds.
**Action:** Bulk fetching the required data (power and type) into memory for the bounds of all sessions and using `bisect` for fast `O(log N)` memory lookups instead of executing individual queries makes the processing almost instantaneous. This is the same optimization pattern applied to trip detection previously.
