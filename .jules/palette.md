## 2024-07-18 - Tooltips for icon-only buttons in Streamlit
**Learning:** Icon-only buttons (like a refresh '↺' button) in Streamlit can be easily made accessible by using the built-in `help` parameter (`st.button('↺', help='Tooltip text')`), which acts as both a visual tooltip and an ARIA label for screen readers.
**Action:** When auditing or adding icon-only buttons in a Streamlit app, always check for and implement the `help` parameter with a descriptive, localized text string.
