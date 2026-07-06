import sqlite3
import time
import os

DB_PATH = "database/id3_data.db"
VIN = "TESTVIN"
BATTERY_KWH = 58

def get_conn():
    return sqlite3.connect(DB_PATH)

from datetime import datetime, timezone

def _adjust_ts(ts: str, delta_s: int) -> str:
    try:
        dt = datetime.fromisoformat(ts)
    except ValueError:
        return ts
    from datetime import timedelta
    dt2 = dt + timedelta(seconds=delta_s)
    return dt2.isoformat()

def _ts_diff_seconds(ts_ref: str, ts_other: str) -> float:
    try:
        a = datetime.fromisoformat(ts_ref)
        b = datetime.fromisoformat(ts_other)
        if a.tzinfo is None and b.tzinfo is not None:
            b = b.replace(tzinfo=None)
        elif a.tzinfo is not None and b.tzinfo is None:
            a = a.replace(tzinfo=None)
        return abs((a - b).total_seconds())
    except Exception:
        return 99999
DRIVING_STATES = {"driving", "ignition_on"}

def detect_trips():
    rows = get_conn().execute(
        f"SELECT timestamp, payload FROM messages "
        f"WHERE topic LIKE '%{VIN}/state' ORDER BY timestamp"
    ).fetchall()
    trips, trip_start, prev_state = [], None, None

    for ts_str, raw_state in rows:
        state = raw_state.strip()
        if not state:
            continue
        if prev_state in (None, "parked", "charging") and state in DRIVING_STATES:
            trip_start = ts_str
        elif prev_state in DRIVING_STATES and state in ("parked", "charging") and trip_start:
            conn = get_conn()

            def odo_at(t, _conn=conn):
                near = _conn.execute(
                    f"SELECT payload, timestamp FROM messages WHERE topic LIKE '%{VIN}/odometer' "
                    f"AND timestamp >= ? AND timestamp <= ? ORDER BY timestamp ASC LIMIT 1",
                    (_adjust_ts(t, -2), _adjust_ts(t, 2)),
                ).fetchone()
                if near:
                    return float(near[0])
                before = _conn.execute(
                    f"SELECT payload, timestamp FROM messages WHERE topic LIKE '%{VIN}/odometer' "
                    f"AND timestamp <= ? ORDER BY timestamp DESC LIMIT 1", (t,)
                ).fetchone()
                if before:
                    age_s = _ts_diff_seconds(t, before[1])
                    if age_s < 300:
                        return float(before[0])
                after = _conn.execute(
                    f"SELECT payload FROM messages WHERE topic LIKE '%{VIN}/odometer' "
                    f"AND timestamp > ? ORDER BY timestamp ASC LIMIT 1", (t,)
                ).fetchone()
                return float(after[0]) if after else (float(before[0]) if before else None)

            def soc_at(t, _conn=conn):
                r = _conn.execute(
                    "SELECT payload FROM messages WHERE topic LIKE '%drives/primary/level' "
                    "AND timestamp <= ? ORDER BY timestamp DESC LIMIT 1", (t,)
                ).fetchone()
                return float(r[0]) if r and r[0] else None

            def pos_at(t):
                lat = conn.execute(
                    f"SELECT payload FROM messages WHERE topic = 'carconnectivity/0/garage/{VIN}/position/latitude' "
                    f"AND timestamp <= ? ORDER BY timestamp DESC LIMIT 1", (t,)
                ).fetchone()
                lon = conn.execute(
                    f"SELECT payload FROM messages WHERE topic = 'carconnectivity/0/garage/{VIN}/position/longitude' "
                    f"AND timestamp <= ? ORDER BY timestamp DESC LIMIT 1", (t,)
                ).fetchone()
                try:
                    return (float(lat[0]), float(lon[0])) if lat and lon and lat[0] and lon[0] else (None, None)
                except (ValueError, TypeError):
                    return (None, None)

            def city_at(t):
                r = conn.execute(
                    "SELECT payload FROM messages WHERE topic LIKE '%position_location/city' "
                    "AND timestamp <= ? ORDER BY timestamp DESC LIMIT 1", (t,)
                ).fetchone()
                return r[0] if r else None

            def _parse_ts(ts):
                dt = datetime.fromisoformat(ts)
                return dt.replace(tzinfo=None) if dt.tzinfo else dt

            start_dt  = _parse_ts(trip_start)
            end_dt    = _parse_ts(ts_str)
            duration  = end_dt - start_dt
            odo_start = odo_at(trip_start)
            odo_end   = odo_at(ts_str)
            distance  = round(odo_end - odo_start, 1) if odo_start and odo_end else None
            soc_start = soc_at(trip_start)
            soc_end   = soc_at(ts_str)
            energy    = round((soc_start - soc_end) * BATTERY_KWH / 100, 2) if soc_start and soc_end else None
            efficiency = round(energy / distance * 100, 1) if energy and distance and distance > 0 else None
            lat_s, lon_s = pos_at(trip_start)
            lat_e, lon_e = pos_at(ts_str)

            trips.append({
                "start": start_dt, "end": end_dt, "duration": duration,
                "distance_km": distance, "energy_kwh": energy, "efficiency": efficiency,
                "soc_start": soc_start, "soc_end": soc_end,
                "lat_start": lat_s, "lon_start": lon_s,
                "lat_end": lat_e, "lon_end": lon_e,
                "city_start": city_at(trip_start),
                "city_end":   city_at(ts_str),
            })
            trip_start = None
        prev_state = state
    return trips

t0 = time.time()
res = detect_trips()
t1 = time.time()
print(f"detect_trips took {t1 - t0:.4f} seconds for {len(res)} trips")
