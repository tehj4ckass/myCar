## 2026-07-10 - Fix XSS vulnerabilities in unsafe_allow_html Streamlit render
**Vulnerability:** User-controlled strings coming from MQTT like `est_done` and `last_data_ts` were embedded directly into HTML using Streamlit's `st.markdown(..., unsafe_allow_html=True)` without HTML escaping, opening the dashboard to Stored XSS vulnerabilities.
**Learning:** Even though basic escaping checks were in place, dynamically inserted parameters or timestamps in f-strings must also be explicitly cast, escaped with `html.escape()`, or verified as safe (e.g. floats).
**Prevention:** Always sanitize or escape any variables that are formatted directly into raw HTML being passed to frontend libraries using `unsafe_allow_html=True`.
