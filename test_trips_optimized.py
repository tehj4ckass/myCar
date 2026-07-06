import sqlite3
import time
import os
from collections import defaultdict
import bisect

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

def detect_trips_optimized():
    conn = get_conn()

    # 1. Fetch all trip boundaries
    rows = conn.execute(
        f"SELECT timestamp, payload FROM messages "
        f"WHERE topic LIKE '%' || ? || '/state' ORDER BY timestamp", (VIN,)
    ).fetchall()

    trips_boundaries = []
    trip_start, prev_state = None, None
    for ts_str, raw_state in rows:
        state = raw_state.strip()
        if not state: continue
        if prev_state in (None, "parked", "charging") and state in DRIVING_STATES:
            trip_start = ts_str
        elif prev_state in DRIVING_STATES and state in ("parked", "charging") and trip_start:
            trips_boundaries.append((trip_start, ts_str))
            trip_start = None
        prev_state = state

    if not trips_boundaries:
        return []

    # Bulk fetch needed topics
    topics_to_fetch = [
        f"%{VIN}/odometer",
        f"%drives/primary/level",
        f"carconnectivity/0/garage/{VIN}/position/latitude",
        f"carconnectivity/0/garage/{VIN}/position/longitude",
        f"%position_location/city"
    ]

    data_by_topic = defaultdict(list)
    for topic in topics_to_fetch:
        if "%" in topic:
            rows = conn.execute("SELECT timestamp, payload FROM messages WHERE topic LIKE ? ORDER BY timestamp", (topic,)).fetchall()
        else:
            rows = conn.execute("SELECT timestamp, payload FROM messages WHERE topic = ? ORDER BY timestamp", (topic,)).fetchall()

        # Unzip into (timestamps, values) for fast binary search
        if rows:
            tss, vals = zip(*rows)
            data_by_topic[topic] = (list(tss), list(vals))
        else:
            data_by_topic[topic] = ([], [])

    def get_at(topic_pattern, t, strategy="before"):
        tss, vals = data_by_topic.get(topic_pattern, ([], []))
        if not tss: return None

        idx = bisect.bisect_right(tss, t)
        if strategy == "before":
            if idx > 0: return vals[idx - 1]
            return None
        elif strategy == "after":
            if idx < len(tss): return vals[idx]
            return None
        elif strategy == "near":
            # try near (within 2 secs) -> before (if <5 min) -> after
            t_min = _adjust_ts(t, -2)
            t_max = _adjust_ts(t, 2)

            idx_near = bisect.bisect_left(tss, t_min)
            if idx_near < len(tss) and tss[idx_near] <= t_max:
                return vals[idx_near]

            before_val = None
            before_ts = None
            if idx > 0:
                before_val = vals[idx-1]
                before_ts = tss[idx-1]
                if _ts_diff_seconds(t, before_ts) < 300:
                    return before_val

            if idx < len(tss):
                return vals[idx]

            return before_val

        return None

    def odo_at(t):
        val = get_at(f"%{VIN}/odometer", t, strategy="near")
        return float(val) if val is not None else None

    def soc_at(t):
        val = get_at(f"%drives/primary/level", t, strategy="before")
        return float(val) if val is not None and val else None

    def pos_at(t):
        lat_v = get_at(f"carconnectivity/0/garage/{VIN}/position/latitude", t, strategy="before")
        lon_v = get_at(f"carconnectivity/0/garage/{VIN}/position/longitude", t, strategy="before")
        try:
            return (float(lat_v), float(lon_v)) if lat_v and lon_v else (None, None)
        except (ValueError, TypeError):
            return (None, None)

    def city_at(t):
        return get_at(f"%position_location/city", t, strategy="before")

    def _parse_ts(ts):
        dt = datetime.fromisoformat(ts)
        return dt.replace(tzinfo=None) if dt.tzinfo else dt

    trips = []
    for t_start, t_end in trips_boundaries:
        start_dt  = _parse_ts(t_start)
        end_dt    = _parse_ts(t_end)
        duration  = end_dt - start_dt

        odo_start = odo_at(t_start)
        odo_end   = odo_at(t_end)
        distance  = round(odo_end - odo_start, 1) if odo_start and odo_end else None

        soc_start = soc_at(t_start)
        soc_end   = soc_at(t_end)
        energy    = round((soc_start - soc_end) * BATTERY_KWH / 100, 2) if soc_start and soc_end else None
        efficiency = round(energy / distance * 100, 1) if energy and distance and distance > 0 else None

        lat_s, lon_s = pos_at(t_start)
        lat_e, lon_e = pos_at(t_end)

        trips.append({
            "start": start_dt, "end": end_dt, "duration": duration,
            "distance_km": distance, "energy_kwh": energy, "efficiency": efficiency,
            "soc_start": soc_start, "soc_end": soc_end,
            "lat_start": lat_s, "lon_start": lon_s,
            "lat_end": lat_e, "lon_end": lon_e,
            "city_start": city_at(t_start),
            "city_end":   city_at(t_end),
        })

    return trips

t0 = time.time()
res = detect_trips_optimized()
t1 = time.time()
print(f"detect_trips_optimized took {t1 - t0:.4f} seconds for {len(res)} trips")
