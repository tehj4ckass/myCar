## 2025-02-14 - Fix SQL Injection Vulnerability in Dashboard

**Vulnerability:** SQL injection via string interpolation with f-strings, specifically incorporating untrusted `VIN` environment variables directly into SQLite queries instead of using proper parameterized queries.
**Learning:** SQLite query parameterization using `?` cannot safely parameterize values inside SQL string literals like `'%?%'`. Proper mitigation for `LIKE` clauses requires using the database engine's string concatenation (e.g., `LIKE '%' || ? || '%'`) combined with parameter placeholders.
**Prevention:** Strictly enforce using parameter tuples in all database execution statements. Use code scanners to prevent interpolating environment variables or unverified strings into SQL strings.
