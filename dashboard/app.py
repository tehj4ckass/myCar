import streamlit as st

st.set_page_config(
    page_title="Polestar 2 Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Polestar-Stern (Pfeil-Pfade aus media/Polestar_logo_2020.svg, ohne
# Hintergrund-Rect; zweitonig wie das Original-Emblem).
_STAR_SVG = """<svg viewBox="145 114 428 433" style="width:26px;height:auto;display:block;margin:0 auto;">
<path fill="#B9B9BD" fill-rule="evenodd" d="M356.74,335V530.91l-8,9.73L315.68,376Z"/>
<path fill="#B9B9BD" fill-rule="evenodd" d="M360,325.94V130l8-9.73,33.06,164.61Z"/>
<path fill="#F2F2F2" fill-rule="evenodd" d="M315.68,376,151.08,343l9.72-8H356.74Z"/>
<path fill="#F2F2F2" fill-rule="evenodd" d="M401.09,284.89,565.69,318l-9.72,8H360Z"/>
</svg>"""

# Global sidebar styling injected once here
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@24,400,0,0');
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@300;400;500&display=swap');

/* Fix Material Symbols icons by providing a font with a ligature table */
[data-testid="stIconMaterial"] {
    font-family: 'Material Symbols Rounded' !important;
}
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"] {
    visibility: visible !important;
    opacity: 1 !important;
}

/* Sidebar shares the page surface — separation via hairline only */
[data-testid="stSidebar"] {
    background: #0B0B0C !important;
    border-right: 1px solid rgba(255,255,255,0.10) !important;
}
[data-testid="stSidebarContent"] {
    display: flex !important;
    flex-direction: column !important;
    padding-top: 0.25rem !important;
}
[data-testid="stSidebarNav"] { order: 2; }

/* Sidebar-Kopf: Stern-Emblem + stille Versal-Caption */
.ps-head { order: 1; padding: 2rem 0.9rem 1.4rem 0.9rem; }
.ps-head .star { opacity: 0.95; }
.ps-head .star svg { width: 34px !important; }
.ps-head .ps-caption {
    display: block;
    text-align: center;
    margin-top: 1rem;
    font-family: 'Archivo', system-ui, sans-serif;
    font-size: 10px;
    font-weight: 500;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: #5C5C61;
}
.sidebar-header-link {
    text-decoration: none !important;
    color: inherit !important;
    display: block;
    cursor: pointer;
}

/* remove streamlit's default block margin around the header element */
[data-testid="stSidebarContent"] [data-testid="stMarkdownContainer"]:has(.ps-head) {
    margin: 0 !important;
    padding: 0 !important;
}
[data-testid="stSidebarContent"] > div:first-child {
    margin-top: 0 !important;
    padding-top: 0 !important;
}

/* Nav: uppercase spec-sheet entries, active = white + gold hairline */
[data-testid="stSidebarNav"] a {
    border-radius: 0 !important;
    margin: 0 0.75rem !important;
    padding: 9px 12px !important;
    border-left: 2px solid transparent !important;
    transition: color 0.15s !important;
}
[data-testid="stSidebarNav"] a span {
    font-family: 'Archivo', system-ui, sans-serif !important;
    font-size: 11px !important;
    font-weight: 500 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.16em !important;
    color: #7A7A7E !important;
}
[data-testid="stSidebarNav"] a:hover { background: transparent !important; }
[data-testid="stSidebarNav"] a:hover span { color: #C9C9CD !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] {
    background: transparent !important;
    border-left: 2px solid #D5A458 !important;
}
[data-testid="stSidebarNav"] a[aria-current="page"] span {
    color: #F2F2F2 !important;
}

/* Minimal loading indicator: pulsing gold dot */
[data-testid="stStatusWidget"] {
    visibility: hidden;
}
[data-testid="stStatusWidget"]::before {
    content: "●";
    visibility: visible;
    display: inline-block;
    color: #D5A458;
    font-size: 0.7rem;
    animation: pulse-dot 1.4s ease-in-out infinite;
    cursor: default;
}
@keyframes pulse-dot {
    0%   { opacity: 0.25; }
    50%  { opacity: 1; }
    100% { opacity: 0.25; }
}
</style>
""", unsafe_allow_html=True)


st.sidebar.markdown(
    f'<a href="/" target="_self" class="sidebar-header-link">'
    f'<div class="ps-head">'
    f'<div class="star">{_STAR_SVG}</div>'
    f'<span class="ps-caption">Polestar 2</span>'
    f'</div>'
    f'</a>',
    unsafe_allow_html=True,
)

pg = st.navigation([
    st.Page("pages/uebersicht.py",  title="Übersicht",     default=True),
    st.Page("pages/laden.py",       title="Ladevorgänge"),
    st.Page("pages/trips.py",       title="Fahrleistung"),
    st.Page("pages/fahrzeug.py",    title="Fahrzeug"),
])
pg.run()
