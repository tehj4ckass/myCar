"""Fahrzeugstatus: Karosserie, Reifen, Gesundheit, Verbindung, Klima.

Alle Daten kommen aus den neuen Polestar-Topics (exterior/health/climatization/
connectivity). Jede Anzeige rendert sauber mit "—", solange noch keine Daten
in der DB sind (vor der Fahrzeug-Kopplung).
"""
import os
from datetime import datetime

import streamlit as st
from streamlit_autorefresh import st_autorefresh

from db import latest
import ui
from ui import BLUE, GRAY, GREEN, ORANGE, RED, card, chip, chip_card, section, to_float

VIN = os.environ.get("VIN", "YOUR_VIN_HERE")

ui.inject_css()
st_autorefresh(interval=300_000, key="fahrzeug_refresh")

# ── Header ────────────────────────────────────────────────────────────────────
h1, h2 = st.columns([9, 1])
with h1:
    st.markdown(
        '<h1 style="font-size:1.6rem;font-weight:700;color:#f1f5f9;padding:4px 0 16px 0;">🚙 Fahrzeug</h1>',
        unsafe_allow_html=True,
    )
with h2:
    st.write("")
    if st.button("↺"):
        st.cache_data.clear()
        st.rerun()


def L(suffix: str):
    v, _ = latest(suffix)
    return v


# ── Verriegelung & Karosserie ─────────────────────────────────────────────────
section("Verriegelung &amp; Karosserie")

lock = (L("exterior/lock") or "").lower()

_CORNERS = [
    ("front_left", "Vorne links"), ("front_right", "Vorne rechts"),
    ("rear_left", "Hinten links"), ("rear_right", "Hinten rechts"),
]
_OPEN_LABEL = {"closed": "zu", "open": "offen", "ajar": "angelehnt"}


def _open_chips(kind: str) -> tuple[list[str], int, int]:
    """Chips for doors/windows; returns (chips, known_count, closed_count)."""
    chips, known, closed = [], 0, 0
    for key, label in _CORNERS:
        state = (L(f"exterior/{kind}/{key}") or "").lower()
        if state in _OPEN_LABEL:
            known += 1
            is_closed = state == "closed"
            closed += is_closed
            chips.append(chip(label, is_closed, _OPEN_LABEL[state]))
        else:
            chips.append(chip(label, None, "—"))
    return chips, known, closed


door_chips, doors_known, doors_closed = _open_chips("doors")
win_chips, wins_known, wins_closed = _open_chips("windows")

c1, c2, c3 = st.columns([1, 2, 2])
with c1:
    if lock == "locked":
        st.markdown(card("🔒 Verriegelung", "Verriegelt", color=GREEN), unsafe_allow_html=True)
    elif lock == "unlocked":
        st.markdown(card("🔓 Verriegelung", "Offen", color=ORANGE), unsafe_allow_html=True)
    else:
        st.markdown(card("🔒 Verriegelung", "—", sub="Keine Daten"), unsafe_allow_html=True)
with c2:
    sub = ("Alle geschlossen" if doors_known == 4 and doors_closed == 4
           else f"{doors_known - doors_closed} offen" if doors_known else "Keine Daten")
    st.markdown(chip_card("🚪 Türen", door_chips, sub=sub), unsafe_allow_html=True)
with c3:
    sub = ("Alle geschlossen" if wins_known == 4 and wins_closed == 4
           else f"{wins_known - wins_closed} offen" if wins_known else "Keine Daten")
    st.markdown(chip_card("🪟 Fenster", win_chips, sub=sub), unsafe_allow_html=True)

st.write("")
_PARTS = [("hood", "Fronthaube"), ("tailgate", "Heckklappe"),
          ("sunroof", "Schiebedach"), ("tank_lid", "Ladeklappe")]
part_chips = []
for key, label in _PARTS:
    state = (L(f"exterior/{key}") or "").lower()
    if state in _OPEN_LABEL:
        part_chips.append(chip(label, state == "closed", _OPEN_LABEL[state]))
    else:
        part_chips.append(chip(label, None, "—"))
connector = (L("charging/connector") or "").lower()
_CONN_LABEL = {"connected": "verbunden", "disconnected": "getrennt", "fault": "Fehler"}
if connector in _CONN_LABEL:
    part_chips.append(chip("Ladestecker", connector != "fault", _CONN_LABEL[connector]))
st.markdown(chip_card("🚗 Klappen &amp; Anschlüsse", part_chips), unsafe_allow_html=True)

# ── Reifendruck ───────────────────────────────────────────────────────────────
section("Reifendruck")

_TYRE_WARN = {
    "no_warning":        (None, GREEN),
    "low_pressure":      ("Druck niedrig", ORANGE),
    "very_low_pressure": ("Druck sehr niedrig!", RED),
    "high_pressure":     ("Druck zu hoch", ORANGE),
}

t_cols = st.columns(4)
for col, (key, label) in zip(t_cols, _CORNERS):
    kpa = to_float(L(f"health/tyres/{key}_kpa"))
    warn = (L(f"health/tyres/{key}_warning") or "").lower()
    warn_label, warn_color = _TYRE_WARN.get(warn, (None, GRAY))
    bar_txt = f"{kpa / 100:.2f} bar" if kpa else "—"
    with col:
        st.markdown(
            card(f"🛞 {label}", bar_txt,
                 sub=warn_label or ("OK" if kpa else "Keine Daten"),
                 color=warn_color if kpa else "#f1f5f9"),
            unsafe_allow_html=True,
        )

# ── Service & Gesundheit ──────────────────────────────────────────────────────
section("Service &amp; Gesundheit")

days_srv = to_float(L("health/days_to_service"))
km_srv   = to_float(L("health/distance_to_service_km"))
batt12v  = (L("health/battery_12v_warning") or "").lower()
service  = (L("health/service_warning") or "").lower()

g1, g2, g3 = st.columns(3)
with g1:
    if days_srv is not None:
        srv_col = GREEN if days_srv > 60 else ORANGE if days_srv > 14 else RED
        sub = f"bzw. {ui.de_int(km_srv)} km" if km_srv else ""
        st.markdown(card("🔧 Nächster Service", f"in {days_srv:.0f} Tagen",
                         sub=sub, color=srv_col), unsafe_allow_html=True)
    else:
        st.markdown(card("🔧 Nächster Service", "—", sub="Keine Daten"), unsafe_allow_html=True)
with g2:
    if batt12v == "no_warning":
        st.markdown(card("🔋 12V-Batterie", "OK", color=GREEN), unsafe_allow_html=True)
    elif batt12v == "too_low":
        st.markdown(card("🔋 12V-Batterie", "Spannung niedrig!", color=RED,
                         sub="Longlived-Streams ggf. deaktivieren (POLESTAR_STREAMS)"),
                    unsafe_allow_html=True)
    else:
        st.markdown(card("🔋 12V-Batterie", "—", sub="Keine Daten"), unsafe_allow_html=True)
with g3:
    if service == "no_warning":
        st.markdown(card("🏥 Service-Warnung", "Keine", color=GREEN), unsafe_allow_html=True)
    elif service:
        st.markdown(card("🏥 Service-Warnung", service.replace("_", " ").title(),
                         color=ORANGE), unsafe_allow_html=True)
    else:
        st.markdown(card("🏥 Service-Warnung", "—", sub="Keine Daten"), unsafe_allow_html=True)

st.write("")
_FLUIDS = [("brake_fluid_warning", "Bremsflüssigkeit"),
           ("engine_coolant_warning", "Kühlmittel"),
           ("washer_fluid_warning", "Wischwasser")]
fluid_chips = []
for key, label in _FLUIDS:
    w = (L(f"health/{key}") or "").lower()
    if w == "no_warning":
        fluid_chips.append(chip(label, True, "OK"))
    elif w:
        fluid_chips.append(chip(label, False, w.replace("_", " ")))
    else:
        fluid_chips.append(chip(label, None, "—"))
st.markdown(chip_card("🧪 Flüssigkeiten", fluid_chips), unsafe_allow_html=True)

# ── Klimatisierung ────────────────────────────────────────────────────────────
section("Klimatisierung")

_CLIMATE_LABEL = {
    "idle":                    ("Aus", GRAY),
    "active":                  ("Aktiv", GREEN),
    "active_with_precleaning": ("Aktiv + Vorreinigung", GREEN),
    "precleaning_only":        ("Vorreinigung", BLUE),
    "heater_active":           ("Heizung aktiv", ORANGE),
    "start_attempt":           ("Startet …", BLUE),
    "start_after_delay":       ("Start verzögert", BLUE),
    "external_power_only":     ("Nur mit Netzstrom", GRAY),
}
climate = (L("climatization/state") or "").lower()
remaining = to_float(L("climatization/remaining_time"))
out_temp = to_float(L("outside_temperature"))

k1, k2 = st.columns(2)
with k1:
    lbl, col = _CLIMATE_LABEL.get(climate, ("—", "#f1f5f9"))
    sub = f"Restzeit: {remaining:.0f} min" if remaining else ""
    st.markdown(card("❄️ Vorklimatisierung", lbl, sub=sub, color=col), unsafe_allow_html=True)
with k2:
    st.markdown(
        card("🌡️ Außentemperatur",
             f"{out_temp:.1f} °C" if out_temp is not None else "—",
             sub="Vom Fahrzeug gemeldet",
             color=BLUE if out_temp is not None and out_temp < 5 else "#f1f5f9"),
        unsafe_allow_html=True,
    )

# ── Verbindung ────────────────────────────────────────────────────────────────
section("Verbindung")

conn_state = (L(f"{VIN}/connection_state") or "").lower()
network    = (L("connectivity/network_type") or "").replace("_", " ").upper()
signal     = (L("connectivity/signal_strength") or "").replace("_", " ").lower()
usage      = (L("availability/usage_mode") or "").lower()
last_upd, last_upd_ts = latest("last_update")

_USAGE_LABEL = {
    "driving": "Fährt", "engine_on": "Zündung an", "active": "Aktiv",
    "convenience": "Komfortmodus", "inactive": "Inaktiv",
    "engine_off": "Zündung aus", "abandoned": "Lange inaktiv",
}

v1, v2, v3 = st.columns(3)
with v1:
    if conn_state == "reachable":
        st.markdown(card("📡 Cloud-Verbindung", "Erreichbar", color=GREEN,
                         sub=f"{network or ''} {('· ' + signal) if signal else ''}".strip()),
                    unsafe_allow_html=True)
    elif conn_state:
        st.markdown(card("📡 Cloud-Verbindung", conn_state.title(), color=ORANGE),
                    unsafe_allow_html=True)
    else:
        st.markdown(card("📡 Cloud-Verbindung", "—", sub="Keine Daten"), unsafe_allow_html=True)
with v2:
    st.markdown(card("🎛️ Fahrzeugmodus", _USAGE_LABEL.get(usage, usage or "—")),
                unsafe_allow_html=True)
with v3:
    age = ui.age_minutes(last_upd)  # payload of polestar/last_update is the ISO timestamp
    if age is not None:
        age_lbl = f"vor {age:.0f} min" if age >= 1 else "gerade eben"
        st.markdown(card("🕐 Letztes Update", age_lbl,
                         sub=(last_upd or "")[:19].replace("T", " ")),
                    unsafe_allow_html=True)
    else:
        st.markdown(card("🕐 Letztes Update", "—", sub="Keine Daten"), unsafe_allow_html=True)

st.caption(f"🕐 {datetime.now().strftime('%d.%m.%Y %H:%M:%S')} · Auto-Refresh alle 5 min")
