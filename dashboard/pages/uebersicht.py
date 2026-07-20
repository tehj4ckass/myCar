import html
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from db import get_conn, latest

VIN         = os.environ.get("VIN", "YOUR_VIN_HERE")
BATTERY_KWH = 58
COST_AC     = 0.25
COST_DC     = 0.60
# Usable capacity drops ~0.3 %/°C below 25 °C (temporary, not degradation) —
# used to normalize per-session SoH estimates to a 25 °C reference.
TEMP_COEFF  = 0.003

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
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #9ca3af;
    margin-bottom: 10px;
}
.card-value {
    font-size: 2rem;
    font-weight: 700;
    line-height: 1.15;
    color: #f1f5f9;
}
.card-sub {
    font-size: 12.5px;
    color: rgba(255,255,255,0.32);
    margin-top: 7px;
    line-height: 1.45;
}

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
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #9ca3af;
    margin-bottom: 14px;
    align-self: flex-start;
}
.gauge-sub {
    font-size: 13px;
    color: rgba(255,255,255,0.32);
    margin-top: 10px;
}

.status-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 13px;
    border-radius: 20px;
    font-size: 12.5px;
    font-weight: 600;
    line-height: 1;
}
.pill-green  { background: rgba(74,222,128,0.1);  color: #4ade80; border: 1px solid rgba(74,222,128,0.2); }
.pill-orange { background: rgba(255,170,0,0.1);   color: #ffaa00; border: 1px solid rgba(255,170,0,0.2); }
.pill-blue   { background: rgba(59,130,246,0.1);  color: #3b82f6; border: 1px solid rgba(59,130,246,0.2); }
.pill-gray   { background: rgba(156,163,175,0.1); color: #9ca3af; border: 1px solid rgba(156,163,175,0.2); }

.section-rule {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 22px 0 14px 0;
}
.section-rule span {
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: rgba(255,255,255,0.28);
    white-space: nowrap;
}
.section-rule::after {
    content: '';
    flex: 1;
    height: 1px;
    background: rgba(255,255,255,0.07);
}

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

.stButton > button {
    background: rgba(59,130,246,0.1) !important;
    color: #3b82f6 !important;
    border: 1px solid rgba(59,130,246,0.2) !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    transition: all 0.15s !important;
    padding: 6px 14px !important;
}
.stButton > button:hover {
    background: rgba(59,130,246,0.2) !important;
    border-color: rgba(59,130,246,0.35) !important;
}
.stCaption { color: rgba(255,255,255,0.22) !important; font-size: 11px !important; }
[data-testid="stAlert"] { border-radius: 10px !important; }
</style>
""", unsafe_allow_html=True)

st_autorefresh(interval=300_000, key="auto_refresh")


def val(v, fmt=None, fallback="—"):
    if v is None:
        return fallback
    try:
        return fmt(v) if fmt else v
    except Exception:
        return fallback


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


def gauge_card(label, pct, sub=""):
    pct = max(0, min(100, float(pct)))
    color = "#4ade80" if pct > 20 else "#ffaa00" if pct > 10 else "#ef4444"

    r = 46
    circ = 2 * 3.14159265 * r
    arc  = circ * 0.75
    gap  = circ - arc
    filled = pct / 100 * arc

    label = html.escape(str(label))
    sub = html.escape(str(sub)) if sub else ""
    # pct and color are safe (float derived and hardcoded)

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


def format_month(m: str) -> str:
    y, mo = int(m[:4]), int(m[5:7])
    return f"{MONTHS_DE[mo]} {y}"


@st.cache_data(ttl=300)
def charge_sessions() -> list:
    """One record per completed charging session (SOC gained > 0).

    A SoH capacity estimate (energy ∫P·dt ÷ ΔSOC) is only attempted when the
    session is long enough (ΔSOC ≥ 20) and has ≥ 3 power readings. ``soh_adj``
    additionally normalizes the estimate to 25 °C battery temperature, since a
    cold pack temporarily reads low without being degraded.
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT timestamp, topic, payload FROM messages
        WHERE topic LIKE '%charging/state'
           OR topic LIKE '%charging/power'
           OR topic LIKE '%drives/primary/level'
           OR topic LIKE '%battery/temperature%'
        ORDER BY timestamp ASC
    """).fetchall()

    ACTIVE = (
        "charging", "charge",
        "charge_state_charging", "charge_state_charging_hv_battery",
        "charge_state_conservation_charging", "charge_state_conserving",
    )
    sessions: list = []

    session_start     = None
    session_start_soc = None
    last_soc          = None
    last_temp         = None
    power_pts:        list = []
    temp_pts:         list = []
    prev              = None

    for ts_str, topic, payload in rows:
        if "charging/state" in topic:
            state = (payload or "").strip().lower()
            if prev not in ACTIVE and state in ACTIVE:
                session_start     = ts_str
                session_start_soc = last_soc
                power_pts         = []
                temp_pts          = [last_temp] if last_temp is not None else []
            elif prev in ACTIVE and state not in ACTIVE and session_start:
                if session_start_soc is not None and last_soc is not None:
                    delta = last_soc - session_start_soc
                    if delta > 0:
                        max_p = max((p for _, p in power_pts), default=0.0)
                        temp  = sum(temp_pts) / len(temp_pts) if temp_pts else None

                        soh_raw = soh_adj = None
                        # SoH estimate: need ≥3 power readings for reliable energy calc
                        if delta >= 20 and len(power_pts) >= 3:
                            try:
                                e_dt = pd.to_datetime(ts_str, format="ISO8601", utc=True)
                                pts  = sorted(power_pts, key=lambda x: x[0])
                                pts.append((e_dt, 0.0))
                                energy_kwh = 0.0
                                for i in range(1, len(pts)):
                                    t0, p0 = pts[i-1]
                                    t1, _  = pts[i]
                                    dt_h = (t1 - t0).total_seconds() / 3600.0
                                    if dt_h > 0:
                                        energy_kwh += p0 * dt_h

                                eff = 0.94 if max_p > 11 else 0.88
                                cap = energy_kwh * eff / (delta / 100)
                                # cap must be physically plausible (±15% of nominal)
                                if BATTERY_KWH * 0.75 < cap < BATTERY_KWH * 1.15:
                                    soh_raw = cap / BATTERY_KWH * 100
                                    soh_adj = (
                                        soh_raw / (1 + TEMP_COEFF * (temp - 25))
                                        if temp is not None else soh_raw
                                    )
                            except Exception:
                                pass

                        sessions.append({
                            "end":        ts_str,
                            "month":      ts_str[:7],
                            "delta_soc":  delta,
                            "energy_kwh": delta * BATTERY_KWH / 100,
                            "cost":       delta * BATTERY_KWH / 100
                                          * (COST_DC if max_p > 11.0 else COST_AC),
                            "max_power":  max_p,
                            "temp":       temp,
                            "soh_raw":    soh_raw,
                            "soh_adj":    soh_adj,
                        })

                session_start     = None
                session_start_soc = None
                power_pts         = []
                temp_pts          = []
            prev = state

        elif "charging/power" in topic and session_start is not None:
            try:
                pwr = float(payload)
                if pwr > 0:
                    power_pts.append((pd.to_datetime(ts_str, format="ISO8601", utc=True), pwr))
            except Exception:
                pass

        elif "drives/primary/level" in topic:
            try:
                last_soc = float(payload)
            except Exception:
                pass

        elif "battery/temperature" in topic:
            try:
                t = float(payload)
                last_temp = t
                if session_start is not None:
                    temp_pts.append(t)
            except Exception:
                pass

    return sessions


@st.cache_data(ttl=300)
def monthly_stats(n: int = 6) -> list:
    conn = get_conn()

    # km driven per month: MAX(odometer) – MIN(odometer)
    odo_rows = conn.execute("""
        SELECT strftime('%Y-%m', timestamp) AS month,
               MIN(CAST(payload AS REAL))   AS first_odo,
               MAX(CAST(payload AS REAL))   AS last_odo
        FROM messages
        WHERE topic LIKE '%/odometer' AND CAST(payload AS REAL) > 0
        GROUP BY month ORDER BY month DESC LIMIT ?
    """, (n,)).fetchall()
    km_by_month = {r[0]: max(0.0, (r[2] or 0) - (r[1] or 0)) for r in odo_rows}

    # NOTE: Per-trip counting and drive-energy-from-SOC used to live here, but the
    # EU Data Act API only reports once per ~15 min and never emits a "driving"
    # state (see eudata/connector.py) — so trip detection is impossible. Monthly
    # consumption is instead estimated from charged energy ÷ distance below.

    energy_by_month: dict = {}
    cost_by_month:   dict = {}
    soh_samples:     dict = {}
    for s in charge_sessions():
        m = s["month"]
        energy_by_month[m] = energy_by_month.get(m, 0) + s["energy_kwh"]
        cost_by_month[m]   = cost_by_month.get(m, 0) + s["cost"]
        if s["soh_adj"] is not None:
            soh_samples.setdefault(m, []).append(s["soh_adj"])

    soh_by_month = {m: sum(v) / len(v) for m, v in soh_samples.items()}

    all_months = sorted(
        set(list(km_by_month) + list(energy_by_month)),
        reverse=True,
    )[:n]

    result = []
    for m in all_months:
        km       = km_by_month.get(m, 0)
        kwh      = energy_by_month.get(m, 0)
        # Consumption estimate: over a full month, energy charged ≈ energy driven,
        # so charged kWh ÷ distance is a reasonable stand-in now that per-trip SOC
        # deltas are no longer available.
        consumption = (kwh / km * 100) if km > 0 and kwh > 0 else None
        soh = soh_by_month.get(m)
        result.append({
            "month":       m,
            "km":          round(km, 0)          if km  > 0   else None,
            "energy_kwh":  round(kwh, 1)          if kwh > 0   else None,
            "cost":        round(cost_by_month.get(m, 0), 2) if cost_by_month.get(m) else None,
            "consumption": round(consumption, 1)  if consumption else None,
            "soh":         round(soh, 1)          if soh        else None,
        })
    return result


# ── Fetch live data ───────────────────────────────────────────────────────────
# Scope identity/state topics to the configured VIN. A bare "/name" suffix would
# also match position-location and charging-station name topics, and the
# connection/state topics must carry the real VIN (not the placeholder).
name,         _ = latest(f"{VIN}/name")
model,        _ = latest(f"{VIN}/model")
last_poll,    _ = latest("last_update")           # last poll attempt (incl. errors)
api_status, api_status_ts = latest("api_status")  # last connector result: "ok" | "HTTP 5xx" | …
batt_level, last_data_ts = latest("drives/primary/level")  # last successful fetch
batt_range,   _ = latest("drives/primary/range")
odometer,     _ = latest("/odometer")
vehicle_state,_ = latest(f"{VIN}/state")
charge_state, _ = latest("charging/state")
charge_power, _ = latest("charging/power")
target_lvl,   _ = latest("charging/settings/target_level")
max_current,  _ = latest("charging/settings/maximum_current")
est_done,     _ = latest("charging/estimated_date_reached")

# ── API status ────────────────────────────────────────────────────────────────
def _api_status(api_status: str | None, api_status_ts: str | None, last_data_ts: str | None):
    """Returns (dot, label) from actual connector status + data freshness."""
    now = datetime.now(timezone.utc)
    def parse(ts):
        if not ts:
            return None
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            return None

    status_dt = parse(api_status_ts)
    data_dt   = parse(last_data_ts)
    status_age = (now - status_dt).total_seconds() / 60 if status_dt else None
    data_age   = (now - data_dt).total_seconds() / 60   if data_dt   else None

    # No data at all yet
    if data_age is None:
        return "⚫", "Keine Daten"

    # We have a recent status report from the connector
    if status_age is not None and status_age < 30:
        if api_status == "ok":
            return "🟢", "OK"
        elif api_status:
            detail = api_status  # e.g. "HTTP 500", "Auth-Fehler"
            return "🔴", f"Keine Verbindung ({detail})"

    # Fallback: derive from data age alone
    if data_age < 30:
        return "🟢", "OK"
    if data_age < 240:
        return "🟡", "Verzögert"
    return "🔴", "Keine Verbindung"

api_dot, api_label = _api_status(api_status, api_status_ts, last_data_ts)

# Data freshness (minutes since last successful fetch). The connector hardcodes
# connection_state="reachable" on every poll, so it can't be trusted to reflect
# whether the car is actually reporting — derive "online" from data age instead.
def _age_minutes(ts: str | None):
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt).total_seconds() / 60
    except Exception:
        return None

_data_age = _age_minutes(last_data_ts)
is_online = _data_age is not None and _data_age < 60

try:
    lvl = float(batt_level) if batt_level else 0.0
except (ValueError, TypeError):
    # A malformed level payload must not blank out the whole Übersicht page.
    lvl = 0.0
# Only treat genuinely-active charge states as "charging"; states such as
# "ready_for_charging"/"conservation"/"error" must not light up the pill.
_ACTIVE_CHARGE_STATES = {
    "charging", "charge",
    "charge_state_charging", "charge_state_charging_hv_battery",
    "charge_state_conservation_charging", "charge_state_conserving",
}
is_charging = (charge_state or "").strip().lower() in _ACTIVE_CHARGE_STATES

# ── Header ────────────────────────────────────────────────────────────────────
# Escape values that originate from MQTT payloads (vehicle nickname, raw state)
# before injecting them into unsafe_allow_html markup, to prevent stored-HTML/JS
# injection via a crafted MQTT message.
vehicle_label = html.escape(name) if name else "VW ID.3"
if is_charging:
    pill = '<span class="status-pill pill-orange">⚡ Lädt</span>'
elif is_online:
    pill = '<span class="status-pill pill-green">● Online</span>'
else:
    pill = '<span class="status-pill pill-gray">○ Offline</span>'

last_ok_str = last_data_ts[:19].replace("T", " ") if last_data_ts else "—"

h_title, h_status = st.columns([3, 2], vertical_alignment="center")
with h_title:
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:12px;">'
        f'<span style="font-size:1.6rem;font-weight:700;color:#f1f5f9;">⚡ {vehicle_label}</span>'
        f'{pill}</div>',
        unsafe_allow_html=True,
    )
with h_status:
    st.markdown(
        f'<div style="text-align:right;line-height:1.7;">'
        f'<span style="font-size:0.72rem;color:#64748b;">Letzter Abruf&ensp;</span>'
        f'<span style="font-size:0.8rem;color:#94a3b8;">{last_ok_str}</span><br>'
        f'{api_dot}&ensp;<span style="font-size:0.78rem;color:#94a3b8;">API</span>'
        f'&ensp;<span style="font-size:0.78rem;color:#e2e8f0;font-weight:500;">{api_label}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
st.markdown('<div style="margin-bottom:12px;"></div>', unsafe_allow_html=True)

# ── Row 1: Gauge + Info Cards ─────────────────────────────────────────────────
c_gauge, c_range, c_odo, c_state = st.columns([1.6, 1, 1, 1])

with c_gauge:
    range_sub = val(batt_range, lambda v: f"⬤ {float(v):.0f} km Reichweite")
    st.markdown(gauge_card("🔋 Akkustand", lvl, sub=range_sub), unsafe_allow_html=True)

with c_range:
    st.markdown(
        card("🛣️ Reichweite",
             val(batt_range, lambda v: f"{float(v):.0f} km"),
             color="#3b82f6"),
        unsafe_allow_html=True,
    )

with c_odo:
    st.markdown(
        card("📏 Kilometerstand",
             val(odometer, lambda v: f"{float(v):,.0f} km".replace(",", ".")),
             sub="Gesamte Lebenszeit"),
        unsafe_allow_html=True,
    )

with c_state:
    state_map = {
        "parked":       ("🅿️ Geparkt",    "#9ca3af"),
        "driving":      ("🚗 Unterwegs",  "#4ade80"),
        "charging":     ("⚡ Lädt",        "#ffaa00"),
        "ignition_on":  ("🔑 Zündung an", "#3b82f6"),
    }
    s_val, s_col = state_map.get(vehicle_state or "", (f"○ {vehicle_state if vehicle_state else '—'}", "#9ca3af"))
    st.markdown(card("🚦 Status", s_val, color=s_col), unsafe_allow_html=True)

st.write("")

# ── Row 2: Charging ───────────────────────────────────────────────────────────
st.markdown('<div class="section-rule"><span>Aktuell</span></div>', unsafe_allow_html=True)

c_chg, c_empty = st.columns([2, 1])

_CHARGE_LABELS = {
    "charging": "⚡ Lädt", "off": "Inaktiv", "invalid": "—",
    "charge_state_charging": "⚡ Lädt",
    "charge_state_charging_hv_battery": "⚡ Lädt",
    "charge_state_conservation_charging": "⚡ Erhaltung",
    "charge_state_conserving": "⚡ Erhaltung",
    "charge_state_ready_for_charging": "Bereit",
    "charge_state_not_ready_for_charging": "Inaktiv",
    "charge_state_charge_purpose_reached_conservation": "Ziel erreicht",
    "charge_state_charge_purpose_reached_not_charging": "Ziel erreicht",
    "charge_state_error": "Fehler",
}
_CURRENT_MAP_UI = {"max_charge_current_ac_maximum": "16", "max_charge_current_ac_reduced": "8"}
def _resolve_amp(v):
    if v is None: return None
    try: return float(v)
    except (ValueError, TypeError):
        m = _CURRENT_MAP_UI.get((v or "").lower()); return float(m) if m else None

with c_chg:
    pwr     = val(charge_power, lambda v: f"{float(v):.1f} kW")
    tgt     = val(target_lvl,   lambda v: f"Ziel {float(v):.0f}%")
    cs      = _CHARGE_LABELS.get((charge_state or "").lower(), "—")
    _amp    = _resolve_amp(max_current)
    chg_sub = f"{tgt} · Max {_amp:.0f} A" if _amp is not None else tgt
    if est_done and is_charging:
        try:
            done_dt   = datetime.fromisoformat(est_done)
            mins_left = int((done_dt - datetime.now(timezone.utc)).total_seconds() / 60)
            if mins_left > 0:
                label = f"{mins_left//60}h {mins_left%60}min" if mins_left >= 60 else f"{mins_left} min"
                chg_sub += f" · ⏱ fertig in {label}"
        except Exception:
            pass
    chg_color = "#ffaa00" if is_charging else "#9ca3af"
    st.markdown(card("⚡ Laden", f"{cs} · {pwr}", sub=chg_sub, color=chg_color), unsafe_allow_html=True)



st.write("")

# ── Row 3: Monatliche Statistiken ─────────────────────────────────────────────
st.markdown('<div class="section-rule"><span>Monatliche Statistiken</span></div>', unsafe_allow_html=True)

stats = monthly_stats()

if stats:
    stats_asc = list(reversed(stats))
    tab_labels = [format_month(s["month"]) for s in stats_asc]
    tabs = st.tabs(tab_labels)

    for tab, s in zip(tabs, stats_asc):
        with tab:
            c1, c2, c3, c4 = st.columns(4)

            with c1:
                st.markdown(
                    card("🛣️ Gefahren",
                         f"{int(s['km']):,} km".replace(",", ".") if s["km"] else "—",
                         sub="In diesem Monat"),
                    unsafe_allow_html=True,
                )
            with c2:
                st.markdown(
                    card("💶 Ladekosten",
                         f"{s['cost']:.2f} €" if s["cost"] else "—",
                         sub=f"{s['energy_kwh']:.1f} kWh geladen" if s["energy_kwh"] else "",
                         color="#ffaa00" if s["cost"] else "#f1f5f9"),
                    unsafe_allow_html=True,
                )
            with c3:
                sub_v = f"~{s['energy_kwh']:.1f} kWh / {int(s['km']):,} km".replace(",", ".") \
                        if s["energy_kwh"] and s["km"] else ""
                st.markdown(
                    card("⚡ Ø Verbrauch",
                         f"{s['consumption']:.1f} kWh/100km" if s["consumption"] else "—",
                         sub=sub_v or "Geschätzt aus Ladung",
                         color="#3b82f6" if s["consumption"] else "#f1f5f9"),
                    unsafe_allow_html=True,
                )
            with c4:
                soh_color = (
                    "#4ade80" if (s["soh"] or 0) > 90
                    else "#ffaa00" if (s["soh"] or 0) > 80
                    else "#ef4444" if s["soh"]
                    else "#9ca3af"
                )
                st.markdown(
                    card("🏥 Batterie-SoH",
                         f"{s['soh']:.1f} %" if s["soh"] else "—",
                         sub="Zu wenig Ladedaten" if not s["soh"] else "",
                         color=soh_color),
                    unsafe_allow_html=True,
                )

else:
    st.info("Noch keine Monatsdaten vorhanden.")

# ── Batterie-Gesundheit: SoH-Trend & Degradation ──────────────────────────────
st.write("")
st.markdown('<div class="section-rule"><span>Batterie-Gesundheit &amp; Degradation</span></div>', unsafe_allow_html=True)

soh_df = pd.DataFrame([s for s in charge_sessions() if s["soh_raw"] is not None])

if len(soh_df) < 3:
    st.info(
        "Noch zu wenige auswertbare Ladevorgänge für eine SoH-Analyse — "
        "benötigt werden mindestens 3 Ladungen mit ≥ 20 % SOC-Hub und "
        "ausreichend Leistungsmesswerten."
    )
else:
    soh_df["t"] = pd.to_datetime(soh_df["end"], format="ISO8601", utc=True)
    soh_df = soh_df.sort_values("t").reset_index(drop=True)

    temp_corr = st.toggle(
        "🌡️ Temperaturkorrektur (Referenz 25 °C)", value=True,
        help="Kalte Akkus liefern vorübergehend weniger nutzbare Kapazität, ohne "
             "degradiert zu sein. Die Korrektur rechnet jede Messung auf 25 °C "
             f"Zelltemperatur um (≈ {TEMP_COEFF * 100:.1f} % pro °C).",
    )
    soh_df["soh"] = soh_df["soh_adj"] if temp_corr else soh_df["soh_raw"]

    # Linear regression: SoH over days since first usable session
    t0     = soh_df["t"].iloc[0]
    x_days = (soh_df["t"] - t0).dt.total_seconds() / 86400.0
    slope_d, intercept = np.polyfit(x_days, soh_df["soh"], 1)
    sigma    = float((soh_df["soh"] - (slope_d * x_days + intercept)).std())
    slope_yr = slope_d * 365.25

    now_utc   = pd.Timestamp.now(tz="UTC")
    soh_now   = float(slope_d * ((now_utc - t0).total_seconds() / 86400.0) + intercept)
    span_days = float(x_days.iloc[-1])
    reliable  = len(soh_df) >= 8 and span_days >= 90

    def threshold_crossing(thr: float):
        """Date at which the fitted trend crosses `thr` (None if it never will)."""
        if slope_d >= 0 or soh_now <= thr:
            return None
        return t0 + pd.Timedelta(days=(thr - intercept) / slope_d)

    c_soh, c_rate, c_prog = st.columns(3)
    with c_soh:
        soh_col = "#4ade80" if soh_now > 90 else "#ffaa00" if soh_now > 80 else "#ef4444"
        st.markdown(
            card("🏥 Aktueller SoH (Trend)", f"{soh_now:.1f} %",
                 sub=f"aus {len(soh_df)} Ladevorgängen · ±{sigma:.1f} % Streuung",
                 color=soh_col),
            unsafe_allow_html=True,
        )
    with c_rate:
        if slope_yr >= 0:
            rate_val, rate_sub, rate_col = (
                "≈ 0 % / Jahr", "Kein messbarer Abbau im Zeitraum", "#4ade80")
        else:
            rate_val = f"{slope_yr:.1f} % / Jahr"
            rate_sub = f"{slope_yr / 12:.2f} % pro Monat (lineare Regression)"
            rate_col = "#4ade80" if slope_yr > -1.5 else "#ffaa00" if slope_yr > -3 else "#ef4444"
        st.markdown(card("📉 Degradation", rate_val, sub=rate_sub, color=rate_col),
                    unsafe_allow_html=True)
    with c_prog:
        d80 = threshold_crossing(80)
        if not reliable:
            p_val, p_sub, p_col = "—", "Zu wenig Daten für Prognose", "#9ca3af"
        elif soh_now <= 80:
            p_val, p_sub, p_col = "unterschritten", "SoH liegt bereits unter 80 %", "#ef4444"
        elif d80 is None:
            p_val, p_sub, p_col = "—", "Kein Abwärtstrend messbar", "#4ade80"
        else:
            yrs = (d80 - now_utc).days / 365.25
            if yrs < 30:
                p_val, p_sub = f"~ {yrs:.1f} Jahre", f"80 % Garantie-Schwelle ca. {d80.strftime('%m/%Y')}"
            else:
                p_val, p_sub = "> 30 Jahre", "80 % praktisch nicht erreichbar"
            p_col = "#3b82f6"
        st.markdown(card("🔮 Prognose 80 %", p_val, sub=p_sub, color=p_col),
                    unsafe_allow_html=True)

    st.write("")

    fig_soh = go.Figure()

    for thr, lbl, col in ((100, "Neuzustand", "#4ade80"),
                          (90,  "90 %",       "#a3e635"),
                          (80,  "Garantie 80 %",       "#ffaa00"),
                          (70,  "Lebensdauerende 70 %", "#ef4444")):
        fig_soh.add_hline(
            y=thr, line=dict(color=col, width=1, dash="dot"), opacity=0.35,
            annotation_text=lbl, annotation_position="top right",
            annotation_font=dict(size=10, color=col),
        )

    # Trend line + ±1σ band, projected 120 days beyond the last sample
    fit_t = pd.date_range(t0, soh_df["t"].max() + pd.Timedelta(days=120), periods=60)
    fit_x = np.array((fit_t - t0).total_seconds()) / 86400.0
    fit_y = slope_d * fit_x + intercept
    fig_soh.add_trace(go.Scatter(
        x=list(fit_t) + list(fit_t[::-1]),
        y=list(fit_y + sigma) + list((fit_y - sigma)[::-1]),
        fill="toself", fillcolor="rgba(59,130,246,0.09)",
        line=dict(width=0), hoverinfo="skip", showlegend=False,
    ))
    fig_soh.add_trace(go.Scatter(
        x=fit_t, y=fit_y, mode="lines", name="Trend (±1σ)",
        line=dict(color="#3b82f6", width=2, dash="dash"),
        hovertemplate="%{x|%d.%m.%Y}<br>Trend: %{y:.1f}%<extra></extra>",
    ))

    m_avg = soh_df.groupby("month")["soh"].mean()
    m_t   = pd.to_datetime([f"{m}-15" for m in m_avg.index], utc=True)
    fig_soh.add_trace(go.Scatter(
        x=m_t, y=m_avg.values, mode="lines+markers", name="Monatsmittel",
        line=dict(color="#00cc88", width=2),
        marker=dict(size=9, symbol="diamond"),
        hovertemplate="%{x|%m/%Y}<br>Ø SoH: %{y:.1f}%<extra></extra>",
    ))

    hover_extra = soh_df.apply(
        lambda r: f"ΔSOC {r['delta_soc']:.0f} % · "
                  + (f"{r['temp']:.0f} °C Akku" if pd.notna(r["temp"]) else "Temp. unbekannt"),
        axis=1,
    )
    fig_soh.add_trace(go.Scatter(
        x=soh_df["t"], y=soh_df["soh"], mode="markers", name="Einzelmessung",
        marker=dict(size=9, color="#93c5fd", opacity=0.85,
                    line=dict(color="#0e1520", width=1)),
        customdata=hover_extra,
        hovertemplate="%{x|%d.%m.%Y}<br>SoH: %{y:.1f}%<br>%{customdata}<extra></extra>",
    ))

    y_min = min(68.0, float(soh_df["soh"].min()) - 3)
    fig_soh.update_layout(
        height=380,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=20, b=10, l=10, r=10),
        font=dict(color="#9ca3af", size=11),
        legend=dict(orientation="h", y=1.1, x=0, bgcolor="rgba(0,0,0,0)"),
        xaxis=dict(gridcolor="rgba(255,255,255,0.05)", zeroline=False),
        yaxis=dict(title="SoH (%)", range=[y_min, 104],
                   gridcolor="rgba(255,255,255,0.05)", zeroline=False),
    )
    st.plotly_chart(fig_soh, use_container_width=True)

    if not reliable:
        st.info(
            f"Für eine belastbare Degradations-Prognose werden mindestens 8 "
            f"auswertbare Ladevorgänge über ≥ 90 Tage benötigt "
            f"(aktuell: {len(soh_df)} Ladevorgänge über {span_days:.0f} Tage)."
        )
    elif slope_d >= 0:
        st.info(
            "Im bisherigen Messzeitraum ist kein Kapazitätsverlust messbar "
            "(Trend flach bzw. positiv — vermutlich überlagern saisonale "
            "Temperatur- und Messeffekte die tatsächliche Degradation). "
            "Eine Schwellen-Prognose ist erst mit längerer Datenhistorie möglich."
        )
    else:
        prog_lines = []
        for thr in (90, 80, 70):
            if soh_now <= thr:
                prog_lines.append(f"**{thr} % SoH**: bereits unterschritten")
                continue
            d = threshold_crossing(thr)
            yrs = (d - now_utc).days / 365.25
            if yrs > 30:
                prog_lines.append(f"**{thr} % SoH**: in > 30 Jahren")
            else:
                prog_lines.append(
                    f"**{thr} % SoH**: voraussichtlich in ca. {yrs:.1f} Jahren "
                    f"({d.strftime('%m/%Y')})"
                )
        st.markdown("🔮 **Prognose** (lineare Extrapolation): " + " · ".join(prog_lines))


# ── Footer ────────────────────────────────────────────────────────────────────
try:
    count = get_conn().execute("SELECT COUNT(*) FROM messages").fetchone()[0]
except Exception:
    count = 0

st.caption(
    f"🕐 {datetime.now().strftime('%d.%m.%Y %H:%M:%S')} · "
    f"Auto-Refresh alle 5 min · {count:,} Datenpunkte"
)
