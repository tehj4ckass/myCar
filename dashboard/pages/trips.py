import html
import os
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from db import get_conn, latest

VIN = os.environ.get("VIN", "YOUR_VIN_HERE")
BATTERY_KWH = 58

MONTHS_DE = {
    1: "Januar", 2: "Februar", 3: "März",     4: "April",
    5: "Mai",    6: "Juni",    7: "Juli",      8: "August",
    9: "September", 10: "Oktober", 11: "November", 12: "Dezember",
}

st.markdown("""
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

.section-rule {
    display: flex; align-items: center; gap: 12px;
    margin: 22px 0 14px 0;
}
.section-rule span {
    font-size: 11px; font-weight: 600; letter-spacing: 0.09em;
    text-transform: uppercase; color: rgba(255,255,255,0.28); white-space: nowrap;
}
.section-rule::after { content:''; flex:1; height:1px; background:rgba(255,255,255,0.07); }

.stButton > button {
    background: rgba(59,130,246,0.1) !important; color: #3b82f6 !important;
    border: 1px solid rgba(59,130,246,0.2) !important; border-radius: 8px !important;
    font-weight: 600 !important;
}
.stButton > button:hover { background: rgba(59,130,246,0.2) !important; }
[data-testid="stAlert"] { border-radius: 10px !important; }
.stCaption { color: rgba(255,255,255,0.22) !important; font-size: 11px !important; }

/* "Not available" note card explaining data that the EU Data Act API drops */
.na-note {
    background: rgba(148,163,184,0.06);
    border: 1px dashed rgba(148,163,184,0.25);
    border-radius: 12px;
    padding: 16px 20px;
    color: #94a3b8;
    font-size: 13px;
    line-height: 1.55;
}
.na-note b { color: #cbd5e1; }
</style>
""", unsafe_allow_html=True)

st_autorefresh(interval=300_000, key="trips_refresh")


def card(label, value, sub="", color="#f1f5f9"):
    label = html.escape(str(label))
    value = html.escape(str(value))
    sub = html.escape(str(sub)) if sub else ""
    color = html.escape(str(color))

    sub_html = f'<div class="card-sub">{sub}</div>' if sub else ""
    return f"""
    <div class="card">
        <div class="card-label">{label}</div>
        <div class="card-value" style="color:{color};">{value}</div>
        {sub_html}
    </div>"""


def format_month(m: str) -> str:
    y, mo = int(m[:4]), int(m[5:7])
    return f"{MONTHS_DE[mo]} {y}"


@st.cache_data(ttl=300)
def monthly_km(n: int = 12) -> list:
    """Kilometres driven per month, derived from the odometer (MAX − MIN).

    The odometer is the only mobility signal the EU Data Act API delivers — there
    is no GPS position and no per-trip data — so all driving stats on this page
    are built from it.
    """
    rows = get_conn().execute("""
        SELECT strftime('%Y-%m', timestamp) AS month,
               MIN(CAST(payload AS REAL))   AS first_odo,
               MAX(CAST(payload AS REAL))   AS last_odo
        FROM messages
        WHERE topic LIKE '%/odometer' AND CAST(payload AS REAL) > 0
        GROUP BY month ORDER BY month DESC LIMIT ?
    """, (n,)).fetchall()
    return [
        {"month": r[0], "km": max(0.0, (r[2] or 0) - (r[1] or 0))}
        for r in rows
    ]


# ── Header ────────────────────────────────────────────────────────────────────
h1, h2 = st.columns([9, 1])
with h1:
    st.markdown(
        '<h1 style="font-size:1.6rem;font-weight:700;color:#f1f5f9;padding:4px 0 16px 0;">🛣️ Fahrleistung</h1>',
        unsafe_allow_html=True,
    )
with h2:
    st.write("")
    if st.button("↺"):
        # Drop the ttl=300 caches so a manual refresh genuinely refetches.
        st.cache_data.clear()
        st.rerun()

# ── Data ──────────────────────────────────────────────────────────────────────
odometer,      _ = latest("/odometer")
vehicle_state, _ = latest(f"{VIN}/state")
km_stats         = monthly_km()

# Status banner (only "parked"/"charging" are ever reported by the EU Data Act API)
state_banners = {
    "parked":   ("🅿️ Fahrzeug geparkt", "info"),
    "charging": ("⚡ Fahrzeug lädt", "info"),
}
msg, kind = state_banners.get(vehicle_state or "", (f"○ Status: {vehicle_state or 'unbekannt'}", "info"))
getattr(st, kind)(msg)

# ── Quick Stats ───────────────────────────────────────────────────────────────
st.markdown('<div class="section-rule"><span>Übersicht</span></div>', unsafe_allow_html=True)

this_month_key = datetime.now().strftime("%Y-%m")
km_this_month  = next((s["km"] for s in km_stats if s["month"] == this_month_key), 0.0)
full_months    = [s for s in km_stats if s["km"] > 0]
avg_km         = sum(s["km"] for s in full_months) / len(full_months) if full_months else 0.0

q1, q2, q3 = st.columns(3)
with q1:
    odo_val = f"{float(odometer):,.0f} km".replace(",", ".") if odometer else "—"
    st.markdown(card("📏 Kilometerstand", odo_val, sub="Gesamte Lebenszeit"), unsafe_allow_html=True)
with q2:
    st.markdown(
        card("🗓️ Diesen Monat", f"{km_this_month:.0f} km" if km_this_month else "—",
             sub=format_month(this_month_key), color="#3b82f6"),
        unsafe_allow_html=True,
    )
with q3:
    st.markdown(
        card("📊 Ø pro Monat", f"{avg_km:.0f} km" if avg_km else "—",
             sub="Verfügbare Monate", color="#4ade80"),
        unsafe_allow_html=True,
    )

# ── Monthly distance chart ────────────────────────────────────────────────────
st.markdown('<div class="section-rule"><span>Gefahrene Kilometer pro Monat</span></div>', unsafe_allow_html=True)

if full_months:
    df = pd.DataFrame(list(reversed(full_months)))   # chronological
    df["Monat"] = df["month"].apply(format_month)

    fig = go.Figure(go.Bar(
        x=df["Monat"], y=df["km"],
        marker=dict(color="#4488ff", opacity=0.85, line=dict(color="#0e1520", width=1.5)),
        text=df["km"].apply(lambda v: f"{v:.0f}"),
        textposition="outside", textfont=dict(color="#4488ff", size=11),
        hovertemplate="<b>%{x}</b><br>%{y:.0f} km<extra></extra>",
    ))
    fig.update_layout(
        height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=16, b=0), font=dict(color="#9ca3af", size=11),
        xaxis=dict(type="category", showgrid=False),
        yaxis=dict(title="km", gridcolor="rgba(255,255,255,0.05)", zeroline=False),
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Noch keine Kilometerdaten vorhanden. Sobald sich der Kilometerstand ändert, erscheint hier die monatliche Fahrleistung.")

# ── Unavailable-data notice ───────────────────────────────────────────────────
st.markdown('<div class="section-rule"><span>Nicht verfügbar</span></div>', unsafe_allow_html=True)
st.markdown(
    '<div class="na-note">'
    'ℹ️ <b>Einzelne Trips, die Standort-Karte und Von/Nach-Orte stehen nicht mehr '
    'zur Verfügung.</b><br>'
    'Die neue EU-Data-Act-Schnittstelle liefert keine GPS-Position und meldet den '
    'Fahrzeugstatus nur etwa alle 15 Minuten – einzelne Fahrten lassen sich damit '
    'nicht mehr zuverlässig erkennen. Die Fahrleistung wird deshalb aus dem '
    'Kilometerstand abgeleitet.'
    '</div>',
    unsafe_allow_html=True,
)

st.caption(f"🕐 {datetime.now().strftime('%d.%m.%Y %H:%M:%S')} · Auto-Refresh alle 5 min")
