"""Shared dashboard styling and card helpers.

Every page had its own copy of the CSS block and the card() helper; this
module is the single source of truth for the visual system.

Design language ("Polestar"): true-neutral near-black, hairline rules instead
of card boxes, one accent color (Swedish gold), thin large numerals, no
shadows, no gradients, radius 0, no emojis. Color is meaning, not decoration:
ACCENT marks "look here" (charging, warnings, active nav), RED marks real
faults, everything OK stays quiet white/gray.
"""
from datetime import datetime, timezone

import streamlit as st

# ── Palette ────────────────────────────────────────────────────────────────────
BG      = "#0B0B0C"                    # page + sidebar background (true neutral)
SURFACE = "#111112"                    # tooltips / secondary surfaces
HAIRLINE = "rgba(255,255,255,0.10)"    # the only separator in the system
ACCENT  = "#D5A458"                    # Swedish gold — charging, power, warnings
RED     = "#E5484D"                    # real faults only (12V, tyres, SoH < 80)
TEXT    = "#F2F2F2"                    # primary values
MUTED   = "#9A9A9F"                    # labels
FAINT   = "#5C5C61"                    # subs, captions, tertiary
GRAY    = MUTED                        # legacy alias (pages: quiet/inactive)

# Chart series colors — used via style_chart() so pages stay hex-free
C_PRIMARY = "#E8E8E8"                  # main data series
C_ACCENT  = ACCENT                     # energy / power / attention series
C_MUTED   = "#6E6E73"                  # context series
C_DIM     = "#3A3A3E"                  # threshold hairlines
CHART_GRID = "rgba(255,255,255,0.06)"

FONT = "'Archivo', 'Helvetica Neue', system-ui, sans-serif"

MONTHS_DE = {
    1: "Januar", 2: "Februar", 3: "März",     4: "April",
    5: "Mai",    6: "Juni",    7: "Juli",      8: "August",
    9: "September", 10: "Oktober", 11: "November", 12: "Dezember",
}

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@300;400;500&display=swap');

*, body { font-family: 'Archivo', 'Helvetica Neue', system-ui, sans-serif !important; }
[data-testid="stIconMaterial"] { font-family: 'Material Symbols Rounded' !important; }
.stApp { background: #0B0B0C !important; color: #F2F2F2; }
.block-container { padding-top: 1.5rem !important; padding-bottom: 2.5rem !important; }
hr { border-color: rgba(255,255,255,0.08) !important; }

/* ── Spec-sheet cell (formerly "card") ─────────────────────────────────────── */
.card {
    background: transparent;
    border: none;
    border-top: 1px solid rgba(255,255,255,0.10);
    border-radius: 0;
    padding: 14px 4px 8px 0;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
}
.card-label {
    font-size: 10.5px; font-weight: 500; letter-spacing: 0.16em;
    text-transform: uppercase; color: #9A9A9F; margin-bottom: 12px;
}
.card-value {
    font-size: 2.1rem; font-weight: 300; line-height: 1.1;
    letter-spacing: -0.01em; color: #F2F2F2;
    font-variant-numeric: tabular-nums;
}
.card-sub { font-size: 12px; color: #5C5C61; margin-top: 8px; line-height: 1.5; }

.gauge-card {
    background: transparent;
    border: none;
    border-top: 1px solid rgba(255,255,255,0.10);
    border-radius: 0;
    padding: 14px 4px 8px 0;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-start;
}
.gauge-label {
    font-size: 10.5px; font-weight: 500; letter-spacing: 0.16em;
    text-transform: uppercase; color: #9A9A9F; margin-bottom: 10px;
    align-self: flex-start;
}
.gauge-sub { font-size: 12px; color: #5C5C61; margin-top: 8px; }

/* ── Status: dot + uppercase text, no colored pill backgrounds ─────────────── */
.status-pill {
    display: inline-flex; align-items: center; gap: 8px;
    padding: 0; border-radius: 0; background: transparent; border: none;
    font-size: 11px; font-weight: 500; line-height: 1;
    letter-spacing: 0.14em; text-transform: uppercase;
}
.pill-accent { color: #D5A458; }
.pill-quiet  { color: #C9C9CD; }
.pill-dim    { color: #5C5C61; }

.section-rule {
    display: flex; align-items: center; gap: 14px;
    margin: 30px 0 16px 0;
}
.section-rule span {
    font-size: 10.5px; font-weight: 500; letter-spacing: 0.16em;
    text-transform: uppercase; color: rgba(255,255,255,0.35); white-space: nowrap;
}
.section-rule::after { content:''; flex:1; height:1px; background:rgba(255,255,255,0.08); }

/* ── Small status chips (doors, windows, warnings) ─────────────────────────── */
.chip-grid { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 2px; }
.chip {
    display: inline-flex; align-items: center; gap: 8px;
    padding: 6px 12px; border-radius: 0;
    font-size: 12px; font-weight: 400;
    background: transparent;
    border: 1px solid rgba(255,255,255,0.10);
    color: #C9C9CD;
}
.chip .dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; }

/* ── One-line status banner ────────────────────────────────────────────────── */
.banner {
    display: flex; align-items: center; gap: 10px;
    border: 1px solid rgba(255,255,255,0.10);
    padding: 11px 16px; margin: 4px 0 8px 0;
    font-size: 12.5px; color: #C9C9CD;
}
.banner-accent { border-left: 2px solid #D5A458; }
.banner .dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; }

/* ── Page header (div, not h1 — Streamlit's own h1 rules would win) ────────── */
.page-h1 {
    font-size: 1.4rem !important; font-weight: 400 !important; color: #F2F2F2;
    letter-spacing: 0; padding: 4px 0 14px 0; margin: 0;
}

/* Hide Streamlit's Deploy button — dashboard chrome, not ours */
.stAppDeployButton { display: none !important; }

/* ── Streamlit widget overrides ────────────────────────────────────────────── */
[data-testid="stTabs"] [data-testid="stTab"] {
    background: transparent !important;
    border-radius: 0 !important;
    color: #6E6E73 !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    letter-spacing: 0.04em !important;
}
[data-testid="stTabs"] [aria-selected="true"] {
    color: #F2F2F2 !important;
    border-bottom: 1px solid #D5A458 !important;
}

[data-testid="metric-container"] {
    background: transparent !important;
    border: none !important;
    border-top: 1px solid rgba(255,255,255,0.10) !important;
    border-radius: 0 !important;
    padding: 14px 4px 8px 0 !important;
}
[data-testid="metric-container"] > label {
    color: #9A9A9F !important; font-size: 10.5px !important;
    font-weight: 500 !important; text-transform: uppercase !important;
    letter-spacing: 0.16em !important;
}
[data-testid="stMetricValue"] > div {
    font-size: 1.8rem !important; font-weight: 300 !important; color: #F2F2F2 !important;
}

.stButton > button {
    background: transparent !important; color: #C9C9CD !important;
    border: 1px solid rgba(255,255,255,0.15) !important; border-radius: 0 !important;
    font-weight: 400 !important; font-size: 13px !important;
    transition: border-color 0.15s !important; padding: 5px 13px !important;
}
.stButton > button:hover {
    border-color: rgba(255,255,255,0.35) !important;
    color: #F2F2F2 !important;
}

[data-testid="stAlertContainer"] {
    background: #111112 !important;
    border: 1px solid rgba(255,255,255,0.10) !important;
    border-radius: 0 !important;
    color: #C9C9CD !important;
}
[data-testid="stAlert"] p { color: #C9C9CD !important; font-size: 12.5px !important; }

.stProgress > div > div { background: rgba(255,255,255,0.08) !important; border-radius: 0 !important; }
.stProgress > div > div > div { background: #D5A458 !important; border-radius: 0 !important; }

.stCaption, [data-testid="stCaptionContainer"] p {
    color: #5C5C61 !important; font-size: 11px !important;
}
[data-testid="stDataFrame"] { border-radius: 0 !important; overflow: hidden !important; }
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def page_header(title: str) -> None:
    st.markdown(f'<div class="page-h1">{title}</div>', unsafe_allow_html=True)


def section(label: str) -> None:
    st.markdown(f'<div class="section-rule"><span>{label}</span></div>',
                unsafe_allow_html=True)


def banner(text: str, accent: bool = False) -> None:
    """One-line status banner replacing st.info/st.success state messages."""
    cls = "banner banner-accent" if accent else "banner"
    dot = ACCENT if accent else FAINT
    st.markdown(
        f'<div class="{cls}"><span class="dot" style="background:{dot};"></span>{text}</div>',
        unsafe_allow_html=True,
    )


def card(label, value, sub="", color=TEXT) -> str:
    sub_html = f'<div class="card-sub">{sub}</div>' if sub else ""
    return f"""
    <div class="card">
        <div class="card-label">{label}</div>
        <div class="card-value" style="color:{color};">{value}</div>
        {sub_html}
    </div>"""


def chip(label: str, ok: bool | None, detail: str = "") -> str:
    """Small inline status chip: quiet dot = ok, gold = attention, dark = unknown."""
    dot = "rgba(255,255,255,0.30)" if ok else C_DIM if ok is None else ACCENT
    detail_html = f'&nbsp;<span style="color:#5C5C61;">{detail}</span>' if detail else ""
    return (f'<span class="chip"><span class="dot" style="background:{dot};"></span>'
            f'{label}{detail_html}</span>')


def chip_card(label: str, chips: list[str], sub: str = "") -> str:
    sub_html = f'<div class="card-sub">{sub}</div>' if sub else ""
    return f"""
    <div class="card">
        <div class="card-label">{label}</div>
        <div class="chip-grid">{''.join(chips)}</div>
        {sub_html}
    </div>"""


def gauge_card(label, pct, sub="", charging: bool = False) -> str:
    pct = max(0, min(100, float(pct)))
    # Ring color: gold while charging or low, red when critical, else quiet white.
    ring = ACCENT if charging else RED if pct <= 10 else ACCENT if pct <= 20 else "#E8E8E8"

    r = 46
    circ = 2 * 3.14159265 * r
    arc  = circ * 0.75
    gap  = circ - arc
    filled = pct / 100 * arc

    svg = f"""
    <svg viewBox="0 0 120 110" style="width:100%;max-width:180px;height:auto;display:block;margin:0 auto;">
      <circle cx="60" cy="62" r="{r}" fill="none"
        stroke="rgba(255,255,255,0.08)" stroke-width="4" stroke-linecap="butt"
        stroke-dasharray="{arc:.2f} {gap:.2f}" transform="rotate(-225 60 62)"/>
      <circle cx="60" cy="62" r="{r}" fill="none"
        stroke="{ring}" stroke-width="4" stroke-linecap="butt"
        stroke-dasharray="{filled:.2f} {circ - filled:.2f}" transform="rotate(-225 60 62)"/>
      <text x="60" y="70" text-anchor="middle"
        fill="#F2F2F2" font-size="30" font-weight="300"
        font-family="Archivo, system-ui, sans-serif">{int(pct)}<tspan
        font-size="12" fill="#9A9A9F" dx="1">%</tspan></text>
    </svg>"""

    sub_html = f'<div class="gauge-sub">{sub}</div>' if sub else ""
    return f"""
    <div class="gauge-card">
        <div class="gauge-label">{label}</div>
        {svg}
        {sub_html}
    </div>"""


def style_chart(fig, height: int = 340):
    """Apply the shared Plotly look: transparent, horizontal hairline grid only,
    Archivo, muted labels, box-free legend. Pages should not set layout colors."""
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=MUTED, size=11),
        margin=dict(t=28, b=8, l=8, r=8),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor="rgba(255,255,255,0.15)",
                        font=dict(family=FONT, color=TEXT, size=11)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0,
                    bgcolor="rgba(0,0,0,0)", borderwidth=0, font=dict(size=10.5)),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, ticks="",
                     linecolor="rgba(255,255,255,0.10)")
    fig.update_yaxes(gridcolor=CHART_GRID, zeroline=False, ticks="",
                     linecolor="rgba(0,0,0,0)")
    return fig


def val(v, fmt=None, fallback="—"):
    if v is None:
        return fallback
    try:
        return fmt(v) if fmt else v
    except Exception:
        return fallback


def to_float(v):
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def de_int(v) -> str:
    """1234567 → '1.234.567'"""
    return f"{v:,.0f}".replace(",", ".")


def format_month(m: str) -> str:
    y, mo = int(m[:4]), int(m[5:7])
    return f"{MONTHS_DE[mo]} {y}"


def parse_utc(ts: str | None):
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    except Exception:
        return None


def age_minutes(ts: str | None):
    dt = parse_utc(ts)
    if dt is None:
        return None
    return (datetime.now(timezone.utc) - dt).total_seconds() / 60
