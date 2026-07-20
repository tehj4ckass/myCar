## 2026-07-06 - Prevent SQL Injection via Parameterized Queries
**Vulnerability:** SQL injection vulnerability by using f-string interpolation directly in the WHERE clause (e.g., `WHERE topic LIKE '%{VIN}/state'`). This exposes the database to injection attacks if the `VIN` variable or other interpolated strings are attacker-controlled.
**Learning:** Even internal variables or environment variables like `VIN` should be treated as untrusted and parameterized to ensure robust security practices and prevent potential SQL injection vectors if sources change. When working with `LIKE` clauses in SQLite, use string concatenation (e.g., `'%' || ? || '/state'`) rather than f-strings to securely bind parameters.
**Prevention:** Never use f-strings or direct concatenation for variables in SQL queries. Always use parameterized queries (e.g., `?` in SQLite) and handle string construction for `LIKE` clauses using database-native concatenation (e.g., `||`).

## 2024-05-18 - Fix XSS in custom Streamlit HTML components
**Vulnerability:** Cross-Site Scripting (XSS) vulnerability due to passing raw, unescaped dynamic variables (e.g., vehicle states, values from database) into Streamlit components using `unsafe_allow_html=True` (e.g., `st.markdown(...)`).
**Learning:** Even when inputs seem to originate from the database or known states, they should be strictly escaped. Relying on manual escaping at call sites is error-prone. The `card` and `gauge_card` helper functions rendering raw HTML must internally escape all string inputs to be safe.
**Prevention:** Always apply `html.escape(str(variable))` to dynamic inputs immediately within the definition of any helper function that generates HTML intended to be passed to Streamlit with `unsafe_allow_html=True`.
