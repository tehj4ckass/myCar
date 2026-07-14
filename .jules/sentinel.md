## YYYY-MM-DD - Streamlit UI Component XSS Vulnerability

**Vulnerability:** The application used `st.markdown(..., unsafe_allow_html=True)` to render custom HTML components (`card()` and `gauge_card()`), but directly interpolated raw variables (labels, values, colors) without escaping them. This allowed potential Cross-Site Scripting (XSS) if malicious payloads were returned from the database or supplied via user inputs.

**Learning:** Streamlit's `unsafe_allow_html=True` circumvents its built-in XSS protections. Any custom HTML generated within the Python backend must handle escaping manually. Additionally, numeric types passed to the component must be cast to strings before applying `html.escape()` to prevent `TypeError` crashes.

**Prevention:** Always wrap dynamically interpolated values in HTML strings with `html.escape(str(value))` before returning them for rendering with `st.markdown(..., unsafe_allow_html=True)`. Ensure variables are cast to strings first to accommodate arbitrary data types safely.
