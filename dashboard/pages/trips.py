import os
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from db import get_conn, latest
import ui
from ui import ACCENT, card, format_month, section

VIN = os.environ.get("VIN", "YOUR_VIN_HERE")
# Polestar 2 Long Range Single Motor (MY2027): 82 kWh brutto, 79 kWh netto (nutzbar)
BATTERY_KWH = 79



ui.inject_css()

st_autorefresh(interval=300_000, key="trips_refresh")


@st.cache_data(ttl=300)
def monthly_km(n: int = 12) -> list:
    """Kilometres driven per month, derived from the odometer (MAX − MIN)."""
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


@st.cache_data(ttl=300)
def gps_track(hours: int = 24) -> pd.DataFrame:
    """Recent GPS track from the polestar location stream.

    lat/lon arrive as separate MQTT messages and the catcher dedupes unchanged
    payloads, so the two series are paired by nearest timestamp (≤ 2 min).
    Timestamps in the DB are naive UTC; sqlite's 'now' is UTC as well.
    """
    rows = get_conn().execute("""
        SELECT timestamp, topic, payload FROM messages
        WHERE (topic LIKE '%/location/lat' OR topic LIKE '%/location/lon')
          AND timestamp >= datetime('now', ?)
        ORDER BY timestamp
    """, (f"-{hours} hours",)).fetchall()
    lats, lons = [], []
    for ts, topic, payload in rows:
        try:
            v = float(payload)
        except (ValueError, TypeError):
            continue
        (lats if topic.endswith("/lat") else lons).append((pd.Timestamp(ts), v))
    if not lats or not lons:
        return pd.DataFrame()
    dlat = pd.DataFrame(lats, columns=["ts", "latitude"]).sort_values("ts")
    dlon = pd.DataFrame(lons, columns=["ts", "longitude"]).sort_values("ts")
    return pd.merge_asof(dlat, dlon, on="ts", direction="nearest",
                         tolerance=pd.Timedelta("120s")).dropna()


# ── Header ────────────────────────────────────────────────────────────────────
h1, h2 = st.columns([9, 1])
with h1:
    ui.page_header("Fahrleistung")
with h2:
    st.write("")
    if st.button("↺"):
        # Drop the ttl=300 caches so a manual refresh genuinely refetches.
        st.cache_data.clear()
        st.rerun()

# ── Data ──────────────────────────────────────────────────────────────────────
odometer,      _ = latest("/odometer")
vehicle_state, _ = latest(f"{VIN}/state")
speed,         _ = latest("/location/speed")
trip_manual,   _ = latest("/trip/manual_km")
trip_auto,     _ = latest("/trip/auto_km")
consumption,   _ = latest("drives/primary/consumption")
consumption_sc,_ = latest("drives/primary/consumption_since_charge")
km_stats         = monthly_km()

state_banners = {
    "parked":   ("Fahrzeug geparkt", False),
    "charging": ("Fahrzeug lädt", True),
    "driving":  ("Fahrzeug unterwegs", True),
}
msg, accent = state_banners.get(vehicle_state or "", (f"Status: {vehicle_state or 'unbekannt'}", False))
_speed = ui.to_float(speed)
if vehicle_state == "driving" and _speed:
    msg += f" · {_speed:.0f} km/h"
ui.banner(msg, accent=accent)

# ── Quick Stats ───────────────────────────────────────────────────────────────
section("Übersicht")

this_month_key = datetime.now().strftime("%Y-%m")
km_this_month  = next((s["km"] for s in km_stats if s["month"] == this_month_key), 0.0)
full_months    = [s for s in km_stats if s["km"] > 0]
avg_km         = sum(s["km"] for s in full_months) / len(full_months) if full_months else 0.0

q1, q2, q3 = st.columns(3)
with q1:
    odo_val = f"{float(odometer):,.0f} km".replace(",", ".") if odometer else "—"
    st.markdown(card("Kilometerstand", odo_val, sub="Gesamte Lebenszeit"), unsafe_allow_html=True)
with q2:
    st.markdown(
        card("Diesen Monat", f"{km_this_month:.0f} km" if km_this_month else "—",
             sub=format_month(this_month_key)),
        unsafe_allow_html=True,
    )
with q3:
    st.markdown(
        card("Ø pro Monat", f"{avg_km:.0f} km" if avg_km else "—",
             sub="Verfügbare Monate"),
        unsafe_allow_html=True,
    )

# ── Bordcomputer ──────────────────────────────────────────────────────────────
section("Bordcomputer")

b1, b2, b3, b4 = st.columns(4)
_tm, _ta = ui.to_float(trip_manual), ui.to_float(trip_auto)
_c, _csc = ui.to_float(consumption), ui.to_float(consumption_sc)
with b1:
    st.markdown(card("Tripzähler", f"{_tm:,.1f} km".replace(",", ".") if _tm is not None else "—",
                     sub="Manuell (TM)"), unsafe_allow_html=True)
with b2:
    st.markdown(card("Tripzähler Auto", f"{_ta:,.1f} km".replace(",", ".") if _ta is not None else "—",
                     sub="Automatik (TA)"), unsafe_allow_html=True)
with b3:
    st.markdown(card("Ø Verbrauch", f"{_c:.1f}" if _c is not None else "—",
                     sub="kWh/100km lt. Bordcomputer"),
                unsafe_allow_html=True)
with b4:
    st.markdown(card("Seit Ladung", f"{_csc:.1f}" if _csc is not None else "—",
                     sub="kWh/100km seit letzter Ladung"),
                unsafe_allow_html=True)

# ── Monthly distance chart ────────────────────────────────────────────────────
section("Gefahrene Kilometer pro Monat")

if full_months:
    df = pd.DataFrame(list(reversed(full_months)))   # chronological
    df["Monat"] = df["month"].apply(format_month)

    fig = go.Figure(go.Bar(
        x=df["Monat"], y=df["km"],
        marker=dict(color=ui.C_PRIMARY, opacity=0.9),
        text=df["km"].apply(lambda v: f"{v:.0f}"),
        textposition="outside", textfont=dict(color=ui.FAINT, size=11),
        hovertemplate="<b>%{x}</b><br>%{y:.0f} km<extra></extra>",
    ))
    ui.style_chart(fig, height=320)
    fig.update_xaxes(type="category")
    fig.update_yaxes(title_text="km")
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Noch keine Kilometerdaten vorhanden. Sobald sich der Kilometerstand ändert, erscheint hier die monatliche Fahrleistung.")

# ── GPS map (Polestar location stream) ────────────────────────────────────────
section("Standort")

lat_str, lat_ts = latest("/location/lat")
lon_str, _      = latest("/location/lon")
track = gps_track(24)

try:
    cur_lat, cur_lon = float(lat_str), float(lon_str)
except (TypeError, ValueError):
    cur_lat = cur_lon = None

if cur_lat is not None and cur_lon is not None:
    if not track.empty:
        st.caption(f"Track der letzten 24 h · {len(track)} GPS-Punkte · "
                   f"letzte Position: {lat_ts or '—'} UTC")
        st.map(track[["latitude", "longitude"]], size=8, color=ACCENT)
    else:
        st.caption(f"Letzte bekannte Position ({lat_ts or '—'} UTC)")
        st.map(pd.DataFrame({"latitude": [cur_lat], "longitude": [cur_lon]}),
               size=12, color=ACCENT)
else:
    st.info("Noch keine GPS-Position empfangen. Sobald der Polestar-Connector "
            "Standortdaten liefert, erscheint hier die Karte.")

st.caption(f"{datetime.now().strftime('%d.%m.%Y %H:%M:%S')} · Auto-Refresh alle 5 min")
