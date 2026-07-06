## 2026-07-06 - Prevent SQL Injection via Parameterized Queries
**Vulnerability:** SQL injection vulnerability by using f-string interpolation directly in the WHERE clause (e.g., `WHERE topic LIKE '%{VIN}/state'`). This exposes the database to injection attacks if the `VIN` variable or other interpolated strings are attacker-controlled.
**Learning:** Even internal variables or environment variables like `VIN` should be treated as untrusted and parameterized to ensure robust security practices and prevent potential SQL injection vectors if sources change. When working with `LIKE` clauses in SQLite, use string concatenation (e.g., `'%' || ? || '/state'`) rather than f-strings to securely bind parameters.
**Prevention:** Never use f-strings or direct concatenation for variables in SQL queries. Always use parameterized queries (e.g., `?` in SQLite) and handle string construction for `LIKE` clauses using database-native concatenation (e.g., `||`).
## 2026-07-06 - Fix SQL Injection in trips.py
**Vulnerability:** SQL injection vulnerability in `get_positions` due to f-string unparameterized query using `VIN` env var.
**Learning:** Even environment variables like `VIN` must be strictly parameterized using `?` to prevent SQL injection risks.
**Prevention:** Always use parameterized queries and string concatenation `||` for SQLite queries, rather than f-strings.
