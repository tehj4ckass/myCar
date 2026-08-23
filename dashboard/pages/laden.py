import html
import os
from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from db import get_conn, latest
import ui
from ui import BLUE, GRAY, GREEN, ORANGE, RED, card, section, val

VIN = os.environ.get("VIN", "YOUR_VIN_HERE")
# Polestar 2 Long Range Single Motor (MY2027): 82 kWh brutto, 79 kWh netto (nutzbar)
BATTERY_KWH = 79
COST_AC = 0.25
COST_DC = 0.60

ui.inject_css()

st_autorefresh(interval=300_000, key="laden_refresh")


@st.cache_data(ttl=300)
def history(suffix, limit=2000):
    # Fetch the most-recent `limit` rows (DESC), then restore chronological order.
    # Ordering ASC with a LIMIT would freeze the chart on the oldest rows once the
    # table grows beyond `limit`.
    rows = get_conn().execute(
        "SELECT timestamp, payload FROM messages WHERE topic LIKE ? ORDER BY id DESC LIMIT ?",
        (f"%{suffix}", limit),
    ).fetchall()
    if not rows:
        return pd.DataFrame()
    rows.reverse()
    df = pd.DataFrame(rows, columns=["timestamp", "value"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="ISO8601", utc=True).dt.tz_convert("Europe/Vienna")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna(subset=["value"])


_CHARGING_STATE_VALUES = {
    "charging", "charge",
    "charge_state_charging", "charge_state_charging_hv_battery",
    "charge_state_conservation_charging", "charge_state_conserving",
}

def _is_active(state: str) -> bool:
    return state.strip().lower() in _CHARGING_STATE_VALUES


def _build_session(conn, session_start: str, ts_str: str) -> dict | None:
    def soc_at(t):
        r = conn.execute(
            "SELECT payload FROM messages WHERE topic LIKE '%drives/primary/level' "
            "AND payload != '' AND timestamp <= ? ORDER BY timestamp DESC LIMIT 1", (t,),
        ).fetchone()
        try:
            return float(r[0]) if r else None
        except (ValueError, TypeError):
            return None

    def _parse_ts(ts):
        dt = datetime.fromisoformat(ts)
        return dt.replace(tzinfo=None) if dt.tzinfo else dt

    start_dt = _parse_ts(session_start)
    end_dt   = _parse_ts(ts_str)
    duration = end_dt - start_dt
    if duration.total_seconds() < 60:
        return None

    s_soc = soc_at(session_start)
    e_soc = soc_at(ts_str)
    energy = round((e_soc - s_soc) * BATTERY_KWH / 100, 2) if s_soc and e_soc else None

    pwr_rows = conn.execute(
        "SELECT payload FROM messages WHERE topic LIKE '%' || ? || '/charging/power' "
        "AND timestamp BETWEEN ? AND ?", (VIN, session_start, ts_str),
    ).fetchall()
    avg_pwr = (
        sum(float(r[0]) for r in pwr_rows if r[0]) / len(pwr_rows)
        if pwr_rows else None
    )

    type_rows = conn.execute(
        "SELECT payload FROM messages WHERE topic LIKE '%' || ? || '/charging/type' "
        "AND timestamp BETWEEN ? AND ?", (VIN, session_start, ts_str),
    ).fetchall()
    def _norm_type(v):
        v = v.strip().lower()
        if v.startswith("charge_type_"):
            v = v[len("charge_type_"):]
        return v
    # "none" = kein Kabel (Polestar), "invalid" = VW-Altbestand — beides ist
    # kein echter Ladetyp und darf die AC/DC-Mehrheitsentscheidung nicht kippen
    types = [_norm_type(r[0]) for r in type_rows
             if r[0].strip().lower() not in ("invalid", "none", "")]
    charge_type = max(set(types), key=types.count) if types else "ac"
    rate = COST_DC if "dc" in charge_type else COST_AC
    cost = round(energy * rate, 2) if energy else None

    return {
        "start": start_dt, "end": end_dt, "duration": duration,
        "start_soc": s_soc, "end_soc": e_soc,
        "energy_kwh": energy, "avg_power": round(avg_pwr, 1) if avg_pwr else None,
        "charge_type": charge_type, "cost": cost,
    }


@st.cache_data(ttl=300)
def detect_sessions():
    conn = get_conn()

    # ── Primary: state-transition based detection ──────────────────────────────
    state_rows = conn.execute(
        "SELECT timestamp, payload FROM messages WHERE topic LIKE '%' || ? || '/charging/state' ORDER BY timestamp",
        (VIN,)
    ).fetchall()

    sessions = []
    session_start, prev = None, None
    state_intervals = []   # track covered time windows for power-fallback dedup

    for ts_str, raw_state in state_rows:
        active = _is_active(raw_state)
        if not _is_active(prev or "") and active:
            session_start = ts_str
        elif _is_active(prev or "") and not active and session_start:
            s = _build_session(conn, session_start, ts_str)
            if s:
                sessions.append(s)
                state_intervals.append((session_start, ts_str))
            session_start = None
        prev = raw_state

    # ── Fallback: power-based detection for sessions with no state entries ──────
    pwr_rows = conn.execute(
        "SELECT timestamp, CAST(payload AS REAL) FROM messages "
        "WHERE topic LIKE '%' || ? || '/charging/power' ORDER BY timestamp",
        (VIN,)
    ).fetchall()

    pwr_start = None
    for i, (ts_str, pwr) in enumerate(pwr_rows):
        in_state_session = any(a <= ts_str <= b for a, b in state_intervals)
        if pwr and pwr > 0 and pwr_start is None and not in_state_session:
            pwr_start = ts_str
        elif (pwr is None or pwr == 0) and pwr_start is not None:
            if not any(a <= pwr_start <= b for a, b in state_intervals):
                s = _build_session(conn, pwr_start, ts_str)
                if s:
                    sessions.append(s)
            pwr_start = None

    sessions.sort(key=lambda s: s["start"])
    return sessions


h1, h2 = st.columns([9, 1])
with h1:
    st.markdown(
        '<h1 style="font-size:1.6rem;font-weight:700;color:#f1f5f9;padding:4px 0 16px 0;">🔌 Ladevorgänge</h1>',
        unsafe_allow_html=True,
    )
with h2:
    st.write("")
    if st.button("↺"):
        # Drop the ttl=300 caches so a manual refresh genuinely refetches
        # instead of re-rendering the same cached data.
        st.cache_data.clear()
        st.rerun()

# ── Fetch current state ───────────────────────────────────────────────────────
charge_state, _ = latest("charging/state")
state_raw,    _ = latest("charging/state_raw")     # feinerer Polestar-Status
charge_power, _ = latest("charging/power")
charge_amps,  _ = latest("charging/current")
charge_volts, _ = latest("charging/voltage")
connector,    _ = latest("charging/connector")
charge_type,  _ = latest("charging/type")
est_done,     _ = latest("charging/estimated_date_reached")
batt_level,   _ = latest("drives/primary/level")
batt_range,   _ = latest("drives/primary/range")
target_lvl,   _ = latest("charging/settings/target_level")
max_current,  _ = latest("charging/settings/maximum_current")

try:
    lvl = float(batt_level) if batt_level else 0.0
except (ValueError, TypeError):
    lvl = 0.0
is_charging = _is_active(charge_state or "")

# Status banner
if is_charging:
    pwr = float(charge_power) if charge_power else 0
    st.success(f"⚡ Fahrzeug lädt · **{pwr:.1f} kW**")
else:
    st.info("🅿️ Fahrzeug lädt gerade nicht")

# ── Aktueller Zustand ─────────────────────────────────────────────────────────
section("Aktueller Zustand")

c1, c2, c3, c4, c5, c6 = st.columns(6)

# Feinere Polestar-Zustände aus charging/state_raw; Fallback: normalisierter state
_RAW_LABELS = {
    "charging":              "⚡ Lädt",
    "smart_charging":        "⚡ Smart-Laden",
    "smart_charging_paused": "⏸ Smart-Pause",
    "done":                  "✅ Fertig",
    "scheduled":             "⏰ Geplant",
    "idle":                  "Inaktiv",
    "discharging":           "🔋 Entladen (V2L)",
    "error":                 "Fehler",
}
_STATE_LABELS = {"off": "Inaktiv", "charging": "⚡ Lädt", "invalid": "—"}
_CONN_SUB = {"connected": "🔌 Angesteckt", "disconnected": "Nicht angesteckt",
             "fault": "⚠️ Stecker-Fehler"}
with c1:
    lc = GREEN if lvl > 20 else ORANGE if lvl > 10 else RED
    st.markdown(card("🔋 Ladestand", f"{lvl:.0f} %", color=lc), unsafe_allow_html=True)
with c2:
    status_lbl = (_RAW_LABELS.get((state_raw or "").lower())
                  or _STATE_LABELS.get((charge_state or "").lower())
                  or (html.escape(charge_state) if charge_state else "—"))
    type_sub = (charge_type or "").upper() if (charge_type or "").lower() in ("ac", "dc", "wireless") else ""
    conn_sub = _CONN_SUB.get((connector or "").lower(), "")
    st.markdown(card("Status", status_lbl,
                     sub=" · ".join(x for x in (type_sub, conn_sub) if x)),
                unsafe_allow_html=True)
with c3:
    pwr_val = f"{float(charge_power):.1f} kW" if charge_power else "—"
    _a, _v = ui.to_float(charge_amps), ui.to_float(charge_volts)
    av_sub = f"{_a:.0f} A · {_v:.0f} V" if _a and _v else ""
    st.markdown(card("⚡ Leistung", pwr_val, sub=av_sub,
                     color=ORANGE if is_charging else "#f1f5f9"), unsafe_allow_html=True)
with c4:
    st.markdown(card("🛣️ Reichweite", f"{float(batt_range):.0f} km" if batt_range else "—", color=BLUE), unsafe_allow_html=True)
with c5:
    if est_done:
        try:
            done_dt   = datetime.fromisoformat(est_done)
            mins_left = int((done_dt - datetime.now(timezone.utc)).total_seconds() / 60)
            if mins_left > 0:
                eta = f"{mins_left//60}h {mins_left%60}min" if mins_left >= 60 else f"{mins_left} min"
                st.markdown(card("⏱ Fertig in", eta), unsafe_allow_html=True)
            else:
                st.markdown(card("⏱ Letzte Ladung", done_dt.strftime("%d.%m. %H:%M")), unsafe_allow_html=True)
        except Exception:
            st.markdown(card("⏱ ETA", est_done[:16]), unsafe_allow_html=True)
    else:
        st.markdown(card("⏱ ETA", "—"), unsafe_allow_html=True)
with c6:
    if target_lvl:
        tgt_f = float(target_lvl)
        remaining = max(tgt_f - lvl, 0) * BATTERY_KWH / 100
        st.markdown(card("⚡ Noch bis Ziel", f"{remaining:.1f} kWh", sub=f"Bis {tgt_f:.0f}%"), unsafe_allow_html=True)
    else:
        st.markdown(card("⚡ Noch bis Ziel", "—"), unsafe_allow_html=True)

if is_charging and target_lvl:
    tgt = float(target_lvl)
    st.progress(min(lvl / tgt, 1.0))

# ── Ladeeinstellungen ─────────────────────────────────────────────────────────
section("Ladeeinstellungen")

s1, s2, s3 = st.columns(3)
with s1:
    st.markdown(card("🎯 Ziel-SoC", f"{float(target_lvl):.0f} %" if target_lvl else "—"), unsafe_allow_html=True)

_amp = ui.to_float(max_current)  # Polestar liefert den Amp-Limit-Wert numerisch
with s2:
    st.markdown(card("⚡ Max. Strom", f"{_amp:.0f} A" if _amp is not None else "—"), unsafe_allow_html=True)
with s3:
    if _amp is not None:
        st.markdown(card("🔌 Max. AC", f"{1.732 * 230 * _amp / 1000:.1f} kW"), unsafe_allow_html=True)
    else:
        st.markdown(card("🔌 Max. AC", "—"), unsafe_allow_html=True)

# ── Timeline Chart ────────────────────────────────────────────────────────────
section("Akku-Verlauf &amp; Ladeleistung")

batt_df  = history("drives/primary/level")
power_df = history("charging/power")
sessions = detect_sessions()

if not batt_df.empty:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(
        x=batt_df["timestamp"], y=batt_df["value"], name="Ladestand (%)",
        fill="tozeroy", line=dict(color="#00cc88", width=2),
        fillcolor="rgba(0,204,136,0.10)",
        hovertemplate="%{y:.0f}%<extra>Ladestand</extra>",
    ), secondary_y=False)
    if target_lvl:
        fig.add_hline(y=float(target_lvl), line_dash="dash",
                      line_color="rgba(100,149,255,0.6)", line_width=1.5,
                      annotation_text=f"Ziel {float(target_lvl):.0f}%",
                      annotation_font_color="rgba(100,149,255,0.9)",
                      secondary_y=False)
    if not power_df.empty and power_df["value"].max() > 0:
        fig.add_trace(go.Scatter(
            x=power_df["timestamp"], y=power_df["value"], name="Ladeleistung (kW)",
            line=dict(color="#ffaa00", width=2, dash="dot"),
            hovertemplate="%{y:.1f} kW<extra>Leistung</extra>",
        ), secondary_y=True)
    for s in sessions:
        fig.add_vrect(x0=s["start"], x1=s["end"],
                      fillcolor="rgba(255,170,0,0.07)", layer="below",
                      line_width=0.5, line_color="rgba(255,170,0,0.25)")
    fig.update_layout(
        height=380, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified", margin=dict(t=10, b=0),
        font=dict(color="#9ca3af", size=11),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                    bgcolor="rgba(14,21,32,0.8)", bordercolor="rgba(255,255,255,0.07)", borderwidth=1),
    )
    fig.update_yaxes(title_text="Ladestand (%)", range=[0, 105],
                     gridcolor="rgba(255,255,255,0.05)", zeroline=False, secondary_y=False)
    fig.update_yaxes(title_text="Leistung (kW)", rangemode="tozero",
                     gridcolor="rgba(255,255,255,0.03)", secondary_y=True)
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.04)")
    st.plotly_chart(fig, use_container_width=True)
    
    # ── Charging Curve (Power vs SoC) ─────────────────────────────────────────
    if not power_df.empty and not batt_df.empty:
        # Merge power and battery level data to correlate them
        # We use merge_asof to match the closest power reading for each SOC reading
        df_curve = pd.merge_asof(
            batt_df.sort_values("timestamp"),
            power_df.sort_values("timestamp"),
            on="timestamp",
            direction="backward",
            suffixes=("_soc", "_pwr")
        )
        df_curve = df_curve[df_curve["value_pwr"] > 0] # Only show points where charging was active
        
        if not df_curve.empty:
            section("Ladekurve (Leistung vs. SOC)")
            fig_curve = go.Figure()
            fig_curve.add_trace(go.Scatter(
                x=df_curve["value_soc"], y=df_curve["value_pwr"],
                mode="markers",
                marker=dict(
                    size=8,
                    color=df_curve["value_pwr"],
                    colorscale="Viridis",
                    showscale=True,
                    colorbar=dict(title="kW", thickness=15, len=0.8)
                ),
                hovertemplate="SOC: %{x}%<br>Leistung: %{y:.1f} kW<extra></extra>"
            ))
            fig_curve.update_layout(
                height=350, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(t=10, b=0), font=dict(color="#9ca3af", size=11),
                xaxis=dict(title="Ladestand (%)", range=[0, 100], gridcolor="rgba(255,255,255,0.05)"),
                yaxis=dict(title="Leistung (kW)", rangemode="tozero", gridcolor="rgba(255,255,255,0.05)"),
            )
            st.plotly_chart(fig_curve, use_container_width=True)
else:
    st.info("Noch keine Akkudaten in der Datenbank.")


# ── Ladesitzungen ─────────────────────────────────────────────────────────────
section("Erkannte Ladevorgänge (Seit März 2026)")

if sessions:
    rows_disp = []
    for s in reversed(sessions):
        dur_m = int(s["duration"].total_seconds() / 60)
        rows_disp.append({
            "Start":           s["start"].strftime("%d.%m.%Y %H:%M"),
            "Ende":            s["end"].strftime("%d.%m.%Y %H:%M"),
            "Dauer":           f"{dur_m//60}h {dur_m%60:02d}min" if dur_m >= 60 else f"{dur_m} min",
            "Start-SoC":       f"{s['start_soc']:.0f} %" if s["start_soc"] else "—",
            "End-SoC":         f"{s['end_soc']:.0f} %"   if s["end_soc"]   else "—",
            "Geladen (kWh)":   f"{s['energy_kwh']:.1f}"  if s["energy_kwh"] else "—",
            "Ø Leistung":      f"{s['avg_power']:.1f} kW" if s["avg_power"] else "—",
            "Typ":             (s.get("charge_type") or "ac").upper(),
            "Kosten (ca.)":    f"{s['cost']:.2f} €" if s.get("cost") else "—",
        })
    st.dataframe(pd.DataFrame(rows_disp), use_container_width=True, hide_index=True)

    total_energy = sum(s["energy_kwh"] or 0 for s in sessions)
    avg_dur      = sum(s["duration"].total_seconds() for s in sessions) / len(sessions) / 60

    st.write("")
    m1, m2, m3, m4 = st.columns(4)
    with m1: st.markdown(card("📋 Ladevorgänge", str(len(sessions)), sub="Seit März 2026"), unsafe_allow_html=True)
    with m2: st.markdown(card("⚡ Gesamt geladen", f"{total_energy:.1f} kWh", sub="Seit März 2026", color="#4ade80"), unsafe_allow_html=True)
    with m3: st.markdown(card("⏱ Ø Ladedauer", f"{avg_dur:.0f} min", sub="Seit März 2026"), unsafe_allow_html=True)
    with m4: st.markdown(card("📊 Ø pro Vorgang", f"{total_energy/len(sessions):.1f} kWh", sub="Seit März 2026"), unsafe_allow_html=True)

    if len(sessions) >= 2:
        chart_data = pd.DataFrame([
            {
                "Date_raw": s["start"].date(),
                "kWh":   s["energy_kwh"] or 0,
                "Kosten": s["cost"] or 0,
            }
            for s in sessions if s["energy_kwh"]
        ])
        if not chart_data.empty:
            # Aggregate by Date_raw
            chart_day = chart_data.groupby("Date_raw").agg({"kWh": "sum", "Kosten": "sum"}).reset_index()
            chart_day = chart_day.sort_values("Date_raw")
            chart_day["Datum"] = chart_day["Date_raw"].apply(lambda x: x.strftime("%d.%m."))

            fig2 = make_subplots(specs=[[{"secondary_y": True}]])
            fig2.add_trace(go.Bar(
                x=chart_day["Datum"], y=chart_day["kWh"],
                name="Geladen (kWh)",
                marker=dict(color="#00cc88", opacity=0.85),
                text=chart_day["kWh"].apply(lambda v: f"{v:.1f}"),
                textposition="outside", textfont=dict(color="#9ca3af", size=10),
            ), secondary_y=False)
            fig2.add_trace(go.Scatter(
                x=chart_day["Datum"], y=chart_day["Kosten"],
                name="Kosten (€)",
                mode="lines+markers+text",
                line=dict(color="#ffaa00", width=2),
                marker=dict(size=7, color="#ffaa00"),
                text=chart_day["Kosten"].apply(lambda v: f"{v:.2f}€"),
                textposition="top center",
                textfont=dict(color="#ffaa00", size=10),
                hovertemplate="%{y:.2f} €<extra>Kosten</extra>",
            ), secondary_y=True)
            fig2.update_layout(
                height=280, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(t=16, b=0), font=dict(color="#9ca3af", size=11),
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                            bgcolor="rgba(14,21,32,0.8)", bordercolor="rgba(255,255,255,0.07)", borderwidth=1),
                xaxis=dict(
                    type="category",
                    categoryorder="array",
                    categoryarray=chart_day["Datum"].tolist(),
                    showgrid=False
                ),
                barmode="group",
            )
            fig2.update_yaxes(title_text="kWh", gridcolor="rgba(255,255,255,0.05)",
                              zeroline=False, secondary_y=False)
            fig2.update_yaxes(title_text="€", gridcolor="rgba(255,255,255,0.03)",
                              zeroline=False, secondary_y=True)
            st.plotly_chart(fig2, use_container_width=True)

        # ── Charging Type Distribution ────────────────────────────────────────
        type_counts = pd.DataFrame([s["charge_type"].upper() for s in sessions if s.get("charge_type")], columns=["Typ"])
        if not type_counts.empty:
            st.write("")
            section("Verteilung Ladetyp (Seit März 2026)")
            dist = type_counts["Typ"].value_counts()
            fig3 = go.Figure(go.Pie(
                labels=dist.index, values=dist.values,
                hole=0.45,
                marker=dict(colors=["#00cc88", "#3b82f6", "#ffaa00"]),
                textinfo="label+percent",
                hovertemplate="<b>%{label}</b><br>%{value} Ladevorgänge<extra></extra>"
            ))
            fig3.update_layout(
                height=260, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(t=0, b=0, l=0, r=0),
                legend=dict(orientation="h", yanchor="bottom", y=-0.1, xanchor="center", x=0.5,
                            font=dict(color="#9ca3af", size=11)),
            )
            st.plotly_chart(fig3, use_container_width=True)
else:
    st.info("Noch keine abgeschlossenen Ladevorgänge erkannt.")


st.caption(f"🕐 {datetime.now().strftime('%d.%m.%Y %H:%M:%S')} · Auto-Refresh alle 5 min · Akku: {BATTERY_KWH} kWh")
