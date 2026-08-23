"""Polestar model objects → MQTT topic dictionaries.

Every builder is defensive: the underlying library wraps a reverse-engineered
gRPC API whose fields can disappear or change without notice, so a missing or
renamed attribute must only drop that one topic — never crash the poll cycle.

Topic suffixes mirror the old eudata/vwcarnet convention so catcher and
dashboard keep working unchanged (they match topics via LIKE '%<suffix>').
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

_LOGGER = logging.getLogger("polestar.mapping")


# ── Generic helpers ────────────────────────────────────────────────────────────

def _enum_name(value) -> str | None:
    """Enum → lowercase name ("CHARGING" → "charging"); None-safe."""
    name = getattr(value, "name", None)
    return name.lower() if isinstance(name, str) else None


def _ts_iso(ts) -> str | None:
    """polestar_api Timestamp (epoch seconds) → ISO-8601 UTC string."""
    secs = getattr(ts, "seconds", None)
    if not secs:
        return None
    try:
        return datetime.fromtimestamp(secs, tz=timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def _put(topics: dict, topic: str, value) -> None:
    if value is not None:
        topics[topic] = value


# ── Charging state normalization ──────────────────────────────────────────────
# ChargingStatus enum (verified against unofficial-polestar-api 0.3.1) →
# dashboard-compatible state ("charging" | "off" | "invalid").
_CHARGING_STATE_MAP = {
    "CHARGING":              "charging",
    "SMART_CHARGING":        "charging",
    "IDLE":                  "off",
    "SCHEDULED":             "off",
    "DONE":                  "off",
    "SMART_CHARGING_PAUSED": "off",
    "DISCHARGING":           "off",   # V2L — not a charge session
    "ERROR":                 "invalid",
    "UNSPECIFIED":           "invalid",
}


def normalize_charging_state(charging_status) -> str:
    raw = getattr(charging_status, "name", "") or ""
    return _CHARGING_STATE_MAP.get(raw, raw.lower() or "invalid")


# ── Per-domain topic builders ─────────────────────────────────────────────────
# Each takes (base, model_obj) and returns {topic: value}. All are also used by
# the corresponding live streams, so poll and stream publish identically.

def battery_topics(base: str, b) -> dict:
    t: dict = {}
    _put(t, f"{base}/drives/primary/level", getattr(b, "charge_level", None))
    _put(t, f"{base}/drives/primary/range", getattr(b, "range_km", None))
    _put(t, f"{base}/drives/primary/consumption", getattr(b, "avg_consumption", None))
    _put(t, f"{base}/drives/primary/consumption_since_charge",
         getattr(b, "avg_consumption_since_charge", None))

    charging_status = getattr(b, "charging_status", None)
    state = normalize_charging_state(charging_status) if charging_status is not None else None
    _put(t, f"{base}/charging/state", state)
    _put(t, f"{base}/charging/state_raw", _enum_name(charging_status))

    # power_watts → kW. Sign convention of the API is unverified (see DAY1.md);
    # the dashboard expects positive kW during charging, so force that.
    watts = getattr(b, "power_watts", None)
    if watts is not None:
        kw = round(watts / 1000.0, 2)
        _put(t, f"{base}/charging/power", abs(kw) if state == "charging" else kw)

    _put(t, f"{base}/charging/current", getattr(b, "current_amps", None))
    _put(t, f"{base}/charging/voltage", getattr(b, "voltage_volts", None))

    ct = _enum_name(getattr(b, "charging_type", None))  # ac | dc | wireless | none
    if ct is not None:
        _put(t, f"{base}/charging/type", ct)
        _put(t, f"{base}/charging/settings/charge_type", ct)

    _put(t, f"{base}/charging/connector",
         _enum_name(getattr(b, "charger_connection_status", None)))
    _put(t, f"{base}/charging/charger_power_status",
         _enum_name(getattr(b, "charger_power_status", None)))

    # time_to_full: assumed minutes (unverified — see DAY1.md)
    ttf = getattr(b, "time_to_full", None)
    if ttf is not None:
        _put(t, f"{base}/charging/time_to_full_minutes", ttf)
        try:
            if int(ttf) > 0 and state == "charging":
                est = datetime.now(timezone.utc) + timedelta(minutes=int(ttf))
                _put(t, f"{base}/charging/estimated_date_reached", est.isoformat())
        except (ValueError, TypeError):
            pass

    _put(t, f"{base}/drives/primary/level_timestamp",
         _ts_iso(getattr(b, "timestamp", None)))
    return t


def odometer_topics(base: str, o) -> dict:
    t: dict = {}
    meters = getattr(o, "odometer_meters", None)
    if meters:
        t[f"{base}/odometer"] = round(meters / 1000.0, 1)  # publish km like eudata
    _put(t, f"{base}/trip/manual_km", getattr(o, "trip_meter_manual_km", None))
    _put(t, f"{base}/trip/auto_km", getattr(o, "trip_meter_automatic_km", None))
    return t


def location_topics(base: str, loc, *, parked: bool = False) -> dict:
    prefix = f"{base}/parked_location" if parked else f"{base}/location"
    t: dict = {}
    coord = getattr(loc, "coordinate", None)
    lat = getattr(coord, "latitude", None)
    lon = getattr(coord, "longitude", None)
    # (0, 0) means "no fix", not the Gulf of Guinea
    if lat and lon:
        t[f"{prefix}/lat"] = lat
        t[f"{prefix}/lon"] = lon
    if not parked:
        _put(t, f"{prefix}/altitude", getattr(loc, "altitude", None))
        _put(t, f"{prefix}/heading", getattr(loc, "heading", None))
        _put(t, f"{prefix}/speed", getattr(loc, "speed", None))
    _put(t, f"{prefix}/timestamp", _ts_iso(getattr(loc, "timestamp", None)))
    return t


def exterior_topics(base: str, e) -> dict:
    t: dict = {}
    lock = getattr(getattr(e, "central_lock", None), "lock_status", None)
    _put(t, f"{base}/exterior/lock", _enum_name(lock))

    for group in ("doors", "windows"):
        obj = getattr(e, group, None)
        if obj is None:
            continue
        for corner in ("front_left", "front_right", "rear_left", "rear_right"):
            _put(t, f"{base}/exterior/{group}/{corner}",
                 _enum_name(getattr(obj, corner, None)))

    for part in ("sunroof", "hood", "tailgate", "tank_lid"):
        _put(t, f"{base}/exterior/{part}", _enum_name(getattr(e, part, None)))
    return t


def health_topics(base: str, h) -> dict:
    t: dict = {}
    _put(t, f"{base}/health/days_to_service", getattr(h, "days_to_service", None))
    _put(t, f"{base}/health/distance_to_service_km",
         getattr(h, "distance_to_service_km", None))
    _put(t, f"{base}/health/service_warning",
         _enum_name(getattr(h, "service_warning", None)))
    _put(t, f"{base}/health/battery_12v_warning",
         _enum_name(getattr(h, "low_voltage_battery_warning", None)))

    for corner in ("front_left", "front_right", "rear_left", "rear_right"):
        _put(t, f"{base}/health/tyres/{corner}_kpa",
             getattr(h, f"{corner}_tyre_pressure_kpa", None))
        _put(t, f"{base}/health/tyres/{corner}_warning",
             _enum_name(getattr(h, f"{corner}_tyre_pressure_warning", None)))

    for fluid in ("brake_fluid", "engine_coolant", "washer_fluid"):
        _put(t, f"{base}/health/{fluid}_warning",
             _enum_name(getattr(h, f"{fluid}_level_warning", None)))
    return t


def climate_topics(base: str, c) -> dict:
    t: dict = {}
    _put(t, f"{base}/climatization/state",
         _enum_name(getattr(c, "running_status", None)))
    _put(t, f"{base}/climatization/remaining_time", getattr(c, "time_remaining", None))
    return t


def connectivity_topics(base: str, vin: str, c) -> dict:
    t: dict = {}
    status = _enum_name(getattr(c, "status", None))
    if status is not None:
        # dashboard convention from eudata: "reachable" when online
        t[f"{base}/garage/{vin}/connection_state"] = (
            "reachable" if status == "connected" else status
        )
    _put(t, f"{base}/connectivity/network_type",
         _enum_name(getattr(c, "network_type", None)))
    _put(t, f"{base}/connectivity/signal_strength",
         _enum_name(getattr(c, "signal_strength", None)))
    return t


def availability_topics(base: str, a) -> dict:
    t: dict = {}
    _put(t, f"{base}/availability/status",
         _enum_name(getattr(a, "availability_status", None)))
    _put(t, f"{base}/availability/usage_mode",
         _enum_name(getattr(a, "usage_mode", None)))
    return t


def weather_topics(base: str, w) -> dict:
    t: dict = {}
    _put(t, f"{base}/outside_temperature", getattr(w, "temperature_celsius", None))
    return t


def charging_settings_topics(base: str, target_soc, amp_limit) -> dict:
    t: dict = {}
    lvl = getattr(target_soc, "target_level", None)
    if lvl:  # 0 = not reported
        t[f"{base}/charging/settings/target_level"] = lvl
    amps = getattr(amp_limit, "amperage_limit", None)
    if amps:
        t[f"{base}/charging/settings/maximum_current"] = amps
    return t


def vehicle_state_topic(base: str, vin: str, charging_state: str | None,
                        usage_mode_name: str | None, speed) -> dict:
    """Derived garage state: driving > charging > parked.

    Unlike the VW EU Data Act feed, usage_mode/speed let us detect driving.
    """
    driving_modes = {"DRIVING", "ENGINE_ON"}
    if (usage_mode_name in driving_modes) or (speed or 0) > 0:
        state = "driving"
    elif charging_state == "charging":
        state = "charging"
    else:
        state = "parked"
    return {f"{base}/garage/{vin}/state": state}
