"""Shared dashboard styling and card helpers.

Every page had its own copy of the CSS block and the card() helper; this
module is the single source of truth for the visual system.
"""
from datetime import datetime, timezone

import streamlit as st

# ── Palette ────────────────────────────────────────────────────────────────────
GREEN  = "#4ade80"
ORANGE = "#ffaa00"
BLUE   = "#3b82f6"
RED    = "#ef4444"
GRAY   = "#9ca3af"
TEXT   = "#f1f5f9"

MONTHS_DE = {
    1: "Januar", 2: "Februar", 3: "März",     4: "April",
    5: "Mai",    6: "Juni",    7: "Juli",      8: "August",
    9: "September", 10: "Oktober", 11: "November", 12: "Dezember",
}

_CSS = """
<style>
*, body { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif !important; }
.stApp { background: #080d14 !important; color: #e8edf5; }
.block-container { padding-top: 1.25rem !important; padding-bottom: 2rem !important; }
hr { border-color: rgba(255,255,255,0.07) !important; }

.card {
    background: #0e1520;
    border-radius: 13px;
    padding: 22px 24px;
    border: 1px solid rgba(255,255,255,0.04);
    box-shadow: 0 4px 24px rgba(0,0,0,0.25);
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: center;
    transition: transform 0.18s ease, border-color 0.18s ease;
}
.card:hover { transform: translateY(-2px); border-color: rgba(255,255,255,0.09); }
.card-label {
    font-size: 11px; font-weight: 600; letter-spacing: 0.09em;
    text-transform: uppercase; color: #9ca3af; margin-bottom: 10px;
}
.card-value { font-size: 2rem; font-weight: 700; line-height: 1.15; color: #f1f5f9; }
.card-sub { font-size: 12.5px; color: rgba(255,255,255,0.32); margin-top: 7px; line-height: 1.45; }

.gauge-card {
    background: #0e1520;
    border-radius: 13px;
    padding: 24px;
    border: 1px solid rgba(255,255,255,0.04);
    box-shadow: 0 4px 24px rgba(0,0,0,0.25);
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    transition: transform 0.18s ease, border-color 0.18s ease;
}
.gauge-card:hover { transform: translateY(-2px); border-color: rgba(255,255,255,0.09); }
.gauge-label {
    font-size: 11px; font-weight: 600; letter-spacing: 0.09em;
    text-transform: uppercase; color: #9ca3af; margin-bottom: 14px;
    align-self: flex-start;
}
.gauge-sub { font-size: 13px; color: rgba(255,255,255,0.32); margin-top: 10px; }

.status-pill {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 5px 13px; border-radius: 20px;
    font-size: 12.5px; font-weight: 600; line-height: 1;
}
.pill-green  { background: rgba(74,222,128,0.1);  color: #4ade80; border: 1px solid rgba(74,222,128,0.2); }
.pill-orange { background: rgba(255,170,0,0.1);   color: #ffaa00; border: 1px solid rgba(255,170,0,0.2); }
.pill-blue   { background: rgba(59,130,246,0.1);  color: #3b82f6; border: 1px solid rgba(59,130,246,0.2); }
.pill-gray   { background: rgba(156,163,175,0.1); color: #9ca3af; border: 1px solid rgba(156,163,175,0.2); }

.section-rule {
    display: flex; align-items: center; gap: 12px;
    margin: 22px 0 14px 0;
}
.section-rule span {
    font-size: 11px; font-weight: 600; letter-spacing: 0.09em;
    text-transform: uppercase; color: rgba(255,255,255,0.28); white-space: nowrap;
}
.section-rule::after { content:''; flex:1; height:1px; background:rgba(255,255,255,0.07); }

/* Small status chips (doors, windows, warnings) */
.chip-grid { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }
.chip {
    display: inline-flex; align-items: center; gap: 7px;
    padding: 7px 12px; border-radius: 9px;
    font-size: 12.5px; font-weight: 500;
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.05);
    color: #cbd5e1;
}
.chip .dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }

/* Tabs styling */
[data-testid="stTabs"] [data-testid="stTab"] {
    background: transparent !important;
    border-radius: 8px 8px 0 0 !important;
    color: #9ca3af !important;
    font-size: 13px !important;
    font-weight: 600 !important;
}
[data-testid="stTabs"] [aria-selected="true"] {
    color: #f1f5f9 !important;
    border-bottom: 2px solid #3b82f6 !important;
}

[data-testid="metric-container"] {
    background: #0e1520 !important;
    border-radius: 12px !important;
    padding: 16px 20px !important;
    border: 1px solid rgba(255,255,255,0.04) !important;
}
[data-testid="metric-container"] > label {
    color: #9ca3af !important; font-size: 11px !important;
    font-weight: 600 !important; text-transform: uppercase !important;
    letter-spacing: 0.09em !important;
}
[data-testid="stMetricValue"] > div {
    font-size: 1.65rem !important; font-weight: 700 !important; color: #f1f5f9 !important;
}

.stButton > button {
    background: rgba(59,130,246,0.1) !important; color: #3b82f6 !important;
    border: 1px solid rgba(59,130,246,0.2) !important; border-radius: 8px !important;
    font-weight: 600 !important; font-size: 13px !important;
    transition: all 0.15s !important; padding: 6px 14px !important;
}
.stButton > button:hover {
    background: rgba(59,130,246,0.2) !important;
    border-color: rgba(59,130,246,0.35) !important;
}
.stCaption { color: rgba(255,255,255,0.22) !important; font-size: 11px !important; }
[data-testid="stAlert"] { border-radius: 10px !important; }
[data-testid="stDataFrame"] { border-radius: 12px !important; overflow: hidden !important; }
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def section(label: str) -> None:
    st.markdown(f'<div class="section-rule"><span>{label}</span></div>',
                unsafe_allow_html=True)


def card(label, value, sub="", color=TEXT) -> str:
    sub_html = f'<div class="card-sub">{sub}</div>' if sub else ""
    return f"""
    <div class="card">
        <div class="card-label">{label}</div>
        <div class="card-value" style="color:{color};">{value}</div>
        {sub_html}
    </div>"""


def chip(label: str, ok: bool | None, detail: str = "") -> str:
    """Small inline status chip: green dot = ok, orange = attention, gray = unknown."""
    dot = GREEN if ok else GRAY if ok is None else ORANGE
    detail_html = f'&nbsp;<span style="color:rgba(255,255,255,0.35);">{detail}</span>' if detail else ""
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


def gauge_card(label, pct, sub="") -> str:
    pct = max(0, min(100, float(pct)))
    color = GREEN if pct > 20 else ORANGE if pct > 10 else RED

    r = 46
    circ = 2 * 3.14159265 * r
    arc  = circ * 0.75
    gap  = circ - arc
    filled = pct / 100 * arc

    svg = f"""
    <svg viewBox="0 0 120 110" style="width:100%;max-width:190px;height:auto;display:block;margin:0 auto;">
      <circle cx="60" cy="62" r="{r}" fill="none"
        stroke="rgba(255,255,255,0.06)" stroke-width="11" stroke-linecap="round"
        stroke-dasharray="{arc:.2f} {gap:.2f}" transform="rotate(-225 60 62)"/>
      <circle cx="60" cy="62" r="{r}" fill="none"
        stroke="{color}" stroke-width="11" stroke-linecap="round"
        stroke-dasharray="{filled:.2f} {circ - filled:.2f}" transform="rotate(-225 60 62)"/>
      <text x="60" y="57" text-anchor="middle"
        fill="{color}" font-size="26" font-weight="700"
        font-family="system-ui,-apple-system,sans-serif">{int(pct)}%</text>
      <text x="60" y="72" text-anchor="middle"
        fill="rgba(255,255,255,0.28)" font-size="8" font-weight="600"
        font-family="system-ui,-apple-system,sans-serif" letter-spacing="0.12em">AKKU</text>
    </svg>"""

    sub_html = f'<div class="gauge-sub">{sub}</div>' if sub else ""
    return f"""
    <div class="gauge-card">
        <div class="gauge-label">{label}</div>
        {svg}
        {sub_html}
    </div>"""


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
