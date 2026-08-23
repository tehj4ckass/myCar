import base64
import os
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Polestar 2 Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Sidebar-Fahrzeugbild: erstes vorhandenes Bild gewinnt (freigestellter
# Polestar 2 "Vapour", generiert aus docs/Polestar2_Vapour.png).
_img_b64 = _img_mime = None
for _candidate in ("/app/polestar2.webp", "/app/polestar2.png"):
    if os.path.exists(_candidate):
        with open(_candidate, "rb") as _f:
            _img_b64 = base64.b64encode(_f.read()).decode()
        _img_mime = "image/webp" if _candidate.endswith(".webp") else "image/png"
        break

# Global sidebar styling injected once here
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@24,400,0,0');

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

[data-testid="stSidebar"] {
    background: #0e1520 !important;
    border-right: 1px solid rgba(255,255,255,0.06) !important;
}
[data-testid="stSidebarContent"] {
    display: flex !important;
    flex-direction: column !important;
    padding-top: 0.25rem !important;
}
[data-testid="stSidebarNav"] { order: 3; }
.car-img-wrap { order: 2; padding: 0.5rem 0.75rem 1rem 0.75rem; }
.app-title { order: 1; padding: 0rem 1rem 0rem 1rem; margin-top: -0.5rem; }
.app-title .mycar {
    font-size: 1.4rem;
    font-weight: 800;
    color: #ffffff;
    letter-spacing: -0.02em;
    transition: color 0.18s ease;
}
.app-title .dash {
    font-size: 1.4rem;
    font-weight: 300;
    color: #8bb4f7; /* Leichtes blau für den Akzent */
}
.car-img-wrap img {
    width: 100%;
    height: auto;
    object-fit: contain;
    display: block;
    filter: drop-shadow(0px 8px 16px rgba(0,0,0,0.4));
    transition: transform 0.18s ease;
}
.sidebar-header-link {
    text-decoration: none !important;
    color: inherit !important;
    display: block;
    cursor: pointer;
}
.sidebar-header-link:hover .mycar {
    color: #8bb4f7 !important;
}
.sidebar-header-link:hover img {
    transform: scale(1.025);
}
/* remove streamlit's default block margin around the image element */
[data-testid="stSidebarContent"] [data-testid="stMarkdownContainer"]:has(.car-img-wrap) {
    margin: 0 !important;
    padding: 0 !important;
}
[data-testid="stSidebarContent"] > div:first-child {
    margin-top: 0 !important;
    padding-top: 0 !important;
}
[data-testid="stSidebarNav"] a {
    border-radius: 9px !important;
    margin: 2px 6px !important;
    padding: 8px 12px !important;
    transition: background 0.15s !important;
}
[data-testid="stSidebarNav"] a:hover {
    background: rgba(59,130,246,0.1) !important;
}
[data-testid="stSidebarNav"] a[aria-current="page"] {
    background: rgba(59,130,246,0.12) !important;
    border-right: 3px solid #3b82f6 !important;
    color: #3b82f6 !important;
}

/* Custom EV themed loading indicator replacing the sports running man */
[data-testid="stStatusWidget"] {
    visibility: hidden;
}
[data-testid="stStatusWidget"]::before {
    content: "⚡";
    visibility: visible;
    display: inline-block;
    font-size: 1.25rem;
    animation: rotate-spark 1.5s linear infinite;
    cursor: default;
}
@keyframes rotate-spark {
    0% { transform: rotate(0deg) scale(0.9); opacity: 0.6; }
    50% { transform: rotate(180deg) scale(1.1); opacity: 1; }
    100% { transform: rotate(360deg) scale(0.9); opacity: 0.6; }
}
</style>
""", unsafe_allow_html=True)


st.sidebar.markdown(
    f'<a href="/" target="_self" class="sidebar-header-link">'
    f'<div class="app-title"><span class="mycar">myCar</span><span class="dash">.dashboard</span></div>'
    f'</a>',
    unsafe_allow_html=True,
)
if _img_b64:
    st.sidebar.markdown(
        f'<a href="/" target="_self" class="sidebar-header-link">'
        f'<div class="car-img-wrap"><img src="data:{_img_mime};base64,{_img_b64}"></div>'
        f'</a>',
        unsafe_allow_html=True,
    )

pg = st.navigation([
    st.Page("pages/uebersicht.py",  title="Übersicht",     icon="🏠", default=True),
    st.Page("pages/laden.py",       title="Ladevorgänge",  icon="🔌"),
    st.Page("pages/trips.py",       title="Fahrleistung",  icon="🛣️"),
    st.Page("pages/fahrzeug.py",    title="Fahrzeug",      icon="🚙"),
])
pg.run()
