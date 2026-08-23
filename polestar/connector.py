"""Polestar (unofficial gRPC API) → MQTT connector.

Two data paths, both feeding the same MQTT topic structure:

1. Poll cycle (default every 10 min): fetches all vehicle domains — battery,
   odometer, location, exterior, health, climate, connectivity, availability,
   charge settings, weather — and pushes ABRP telemetry.
2. Live streams (configurable via POLESTAR_STREAMS): long-lived gRPC streams
   that publish battery/location/odometer updates the moment the car reports
   them — this is what makes charging curves and SoH estimation possible again
   (the 15-min VW polling killed that, see ARCHIVED.md).

The API is reverse-engineered and can change without notice; every failure is
reported on polestar/api_status instead of crashing the service.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import datetime, timezone

import aiohttp
import paho.mqtt.client as mqtt
from polestar_api import PolestarApi
from polestar_api.auth import FileTokenStore
from polestar_api.exceptions import ApiError, AuthError, NetworkError, PolestarError

import mapping

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
_LOGGER = logging.getLogger("polestar")

# ── Config ─────────────────────────────────────────────────────────────────────
MQTT_BROKER      = os.environ.get("MQTT_BROKER", "mosquitto")
MQTT_PORT        = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_USER        = os.environ.get("MQTT_USER", "")
MQTT_PASSWORD    = os.environ.get("MQTT_PASSWORD", "")
POLESTAR_EMAIL   = os.environ.get("POLESTAR_USERNAME", "")
POLESTAR_PASSWORD = os.environ.get("POLESTAR_PASSWORD", "")
POLESTAR_VIN     = os.environ.get("POLESTAR_VIN", "")  # optional: pick this VIN
POLL_INTERVAL    = int(os.environ.get("POLL_INTERVAL_SECONDS", str(10 * 60)))
# Comma list of live streams to keep open. Empty string disables streaming
# entirely (fallback if the 12V battery drain turns out to be a problem).
STREAMS          = [s.strip() for s in os.environ.get(
    "POLESTAR_STREAMS", "battery,location,odometer").split(",") if s.strip()]
TOKEN_STORE_PATH = os.environ.get("TOKEN_STORE_PATH", "/state/tokens.json")
ABRP_TOKEN       = os.environ.get("ABRP_TOKEN", "")
ABRP_API_KEY     = os.environ.get("ABRP_API_KEY", "")
ABRP_API_URL     = "https://api.iternio.com/1/tlm/send"

AUTH_RETRY_SECONDS  = 15 * 60   # don't hammer the login endpoint (account risk)
ERROR_RETRY_SECONDS = 3 * 60


# ── MQTT ───────────────────────────────────────────────────────────────────────

def mqtt_connect() -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    while True:
        try:
            client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
            client.loop_start()
            _LOGGER.info("Connected to MQTT broker %s:%s", MQTT_BROKER, MQTT_PORT)
            return client
        except Exception as e:
            _LOGGER.warning("Waiting for MQTT broker... %s", e)
            time.sleep(5)


def pub(client: mqtt.Client, topic: str, value) -> None:
    if value is None:
        return
    client.publish(topic, str(value), retain=True)


def publish_topics(client: mqtt.Client, topics: dict) -> None:
    for topic, value in topics.items():
        pub(client, topic, value)
        _LOGGER.debug("  %s = %s", topic, value)


# ── ABRP telemetry ────────────────────────────────────────────────────────────

async def push_abrp(session: aiohttp.ClientSession, battery, location, odometer) -> None:
    if not ABRP_TOKEN or battery is None:
        return

    soc = getattr(battery, "charge_level", None)
    if soc is None:
        return

    state = mapping.normalize_charging_state(getattr(battery, "charging_status", None))
    is_charging = state == "charging"
    is_dcfc = is_charging and mapping._enum_name(
        getattr(battery, "charging_type", None)) == "dc"

    tlm: dict = {
        "utc":         int(datetime.now(timezone.utc).timestamp()),
        "soc":         float(soc),
        "is_charging": 1 if is_charging else 0,
        "is_dcfc":     1 if is_dcfc else 0,
    }
    watts = getattr(battery, "power_watts", None)
    if watts is not None:
        # ABRP convention: kW, negative while charging
        kw = watts / 1000.0
        tlm["power"] = -abs(kw) if is_charging else kw
    rng = getattr(battery, "range_km", None)
    if rng:
        tlm["est_battery_range"] = float(rng)

    coord = getattr(location, "coordinate", None) if location else None
    if coord and getattr(coord, "latitude", None) and getattr(coord, "longitude", None):
        tlm["lat"] = coord.latitude
        tlm["lon"] = coord.longitude
    speed = getattr(location, "speed", None) if location else None
    if speed is not None:
        tlm["speed"] = speed

    meters = getattr(odometer, "odometer_meters", None) if odometer else None
    if meters:
        tlm["odometer"] = round(meters / 1000.0, 1)

    params = {"token": ABRP_TOKEN}
    if ABRP_API_KEY:
        params["api_key"] = ABRP_API_KEY
    try:
        async with session.post(
            ABRP_API_URL, params=params, json={"tlm": tlm},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.content_type == "application/json":
                body = await resp.json()
                if body.get("status") == "ok":
                    _LOGGER.info("ABRP: telemetry sent (SOC=%.0f%%, charging=%s)",
                                 tlm["soc"], bool(is_charging))
                else:
                    _LOGGER.warning("ABRP: unexpected response: %s", body)
            else:
                text = await resp.text()
                _LOGGER.warning("ABRP: HTTP %s — %s", resp.status, text[:200])
    except Exception as e:
        _LOGGER.warning("ABRP: push failed: %s", e)


# ── Poll cycle ─────────────────────────────────────────────────────────────────

async def _safe(name: str, coro, errors: list | None = None):
    """Run one getter; a failure only loses that domain, not the cycle."""
    try:
        return await coro
    except asyncio.CancelledError:
        raise
    except Exception as e:
        _LOGGER.warning("Poll %s failed: %s", name, e)
        if errors is not None:
            errors.append(e)
        return None


async def poll_once(vehicle, mqtt_client: mqtt.Client,
                    session: aiohttp.ClientSession, base: str) -> None:
    vin = vehicle.vin
    errors: list = []

    battery      = await _safe("battery", vehicle.get_battery(), errors)
    odometer     = await _safe("odometer", vehicle.get_odometer(), errors)
    location     = await _safe("location", vehicle.get_location(), errors)
    parked_loc   = await _safe("parked_location", vehicle.get_parked_location(), errors)
    exterior     = await _safe("exterior", vehicle.get_exterior(), errors)
    health       = await _safe("health", vehicle.get_health(), errors)
    climate      = await _safe("climate", vehicle.get_climate(), errors)
    connectivity = await _safe("connectivity", vehicle.get_connectivity(), errors)
    availability = await _safe("availability", vehicle.get_availability(), errors)
    target_soc   = await _safe("target_soc", vehicle.get_target_soc(), errors)
    amp_limit    = await _safe("amp_limit", vehicle.get_amp_limit(), errors)
    weather      = await _safe("weather", vehicle.get_weather(), errors)

    results = [battery, odometer, location, parked_loc, exterior, health,
               climate, connectivity, availability, target_soc, amp_limit, weather]
    if all(r is None for r in results):
        # Before handover/pairing every getter returns PERMISSION_DENIED
        # ("User … has no relation to car") — that's a wait-state, not an
        # API outage: report it distinctly and keep the normal poll interval
        # instead of hammering the error-retry path.
        if any("PERMISSION_DENIED" in str(e) for e in errors):
            _LOGGER.warning("No data access yet (vehicle not paired?)")
            pub(mqtt_client, "polestar/api_status",
                "Kein Fahrzeugzugriff (noch nicht gekoppelt?)")
            pub(mqtt_client, "polestar/last_update",
                datetime.now(timezone.utc).isoformat())
            return
        raise ApiError("all poll getters failed")

    topics: dict = {}
    builders = [
        ("battery",      battery,      lambda o: mapping.battery_topics(base, o)),
        ("odometer",     odometer,     lambda o: mapping.odometer_topics(base, o)),
        ("location",     location,     lambda o: mapping.location_topics(base, o)),
        ("parked_loc",   parked_loc,   lambda o: mapping.location_topics(base, o, parked=True)),
        ("exterior",     exterior,     lambda o: mapping.exterior_topics(base, o)),
        ("health",       health,       lambda o: mapping.health_topics(base, o)),
        ("climate",      climate,      lambda o: mapping.climate_topics(base, o)),
        ("connectivity", connectivity, lambda o: mapping.connectivity_topics(base, vin, o)),
        ("availability", availability, lambda o: mapping.availability_topics(base, o)),
        ("weather",      weather,      lambda o: mapping.weather_topics(base, o)),
    ]
    for name, obj, build in builders:
        if obj is None:
            continue
        try:
            topics.update(build(obj))
        except Exception as e:
            _LOGGER.warning("Mapping %s failed: %s", name, e)

    try:
        topics.update(mapping.charging_settings_topics(base, target_soc, amp_limit))
    except Exception as e:
        _LOGGER.warning("Mapping charging settings failed: %s", e)

    charging_state = topics.get(f"{base}/charging/state")
    usage_mode = getattr(getattr(availability, "usage_mode", None), "name", None)
    speed = getattr(location, "speed", None) if location else None
    topics.update(mapping.vehicle_state_topic(base, vin, charging_state, usage_mode, speed))

    topics["polestar/last_update"] = datetime.now(timezone.utc).isoformat()
    publish_topics(mqtt_client, topics)
    _LOGGER.info("Poll: published %d MQTT topics", len(topics))
    pub(mqtt_client, "polestar/api_status", "ok")

    await push_abrp(session, battery, location, odometer)


# ── Live streams ───────────────────────────────────────────────────────────────

def _stream_builder(kind: str, base: str):
    if kind == "battery":
        return lambda item: mapping.battery_topics(base, item)
    if kind == "location":
        return lambda item: mapping.location_topics(base, item)
    if kind == "parked_location":
        return lambda item: mapping.location_topics(base, item, parked=True)
    if kind == "odometer":
        return lambda item: mapping.odometer_topics(base, item)
    if kind == "exterior":
        return lambda item: mapping.exterior_topics(base, item)
    if kind == "climate":
        return lambda item: mapping.climate_topics(base, item)
    return None


async def stream_worker(vehicle, mqtt_client: mqtt.Client, kind: str, base: str) -> None:
    """Keep one long-lived stream open forever, with exponential backoff."""
    build = _stream_builder(kind, base)
    factory = getattr(vehicle, f"stream_{kind}", None)
    if build is None or factory is None:
        _LOGGER.warning("Unknown stream '%s' — skipping", kind)
        return

    backoff = 30
    while True:
        try:
            _LOGGER.info("Stream %s: opening", kind)
            async for item in factory():
                try:
                    topics = build(item)
                    topics["polestar/last_update"] = datetime.now(timezone.utc).isoformat()
                    publish_topics(mqtt_client, topics)
                    _LOGGER.info("Stream %s: %d topics", kind, len(topics))
                except Exception as e:
                    _LOGGER.warning("Stream %s: mapping failed: %s", kind, e)
                backoff = 30  # data flowed → reset backoff
        except asyncio.CancelledError:
            raise
        except Exception as e:
            _LOGGER.warning("Stream %s ended: %s — retry in %ds", kind, e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 15 * 60)


# ── Main ───────────────────────────────────────────────────────────────────────

async def pick_vehicle(api: PolestarApi):
    vehicles = await api.get_vehicles()
    if not vehicles:
        return None
    if POLESTAR_VIN:
        for v in vehicles:
            if v.vin == POLESTAR_VIN:
                return v
        _LOGGER.warning("VIN %s not in account (found: %s) — using first vehicle",
                        POLESTAR_VIN, [v.vin for v in vehicles])
    return vehicles[0]


async def run_session(mqtt_client: mqtt.Client, http: aiohttp.ClientSession) -> None:
    """One API session: auth → pick vehicle → streams + poll loop."""
    os.makedirs(os.path.dirname(TOKEN_STORE_PATH), exist_ok=True)
    api = PolestarApi(
        email=POLESTAR_EMAIL,
        password=POLESTAR_PASSWORD,
        token_store=FileTokenStore(TOKEN_STORE_PATH),
    )
    stream_tasks: list[asyncio.Task] = []
    try:
        await api.async_init()
        vehicle = await pick_vehicle(api)
        if vehicle is None:
            _LOGGER.warning("No vehicle in account yet (car not paired?)")
            pub(mqtt_client, "polestar/api_status", "Kein Fahrzeug im Konto")
            await asyncio.sleep(POLL_INTERVAL)
            return

        vin = vehicle.vin
        base = f"polestar/vehicles/{vin}"
        _LOGGER.info("Vehicle: %s (%s, MY%s)", vin,
                     getattr(vehicle, "model_name", "?"),
                     getattr(vehicle, "model_year", "?"))
        pub(mqtt_client, f"{base}/name",
            getattr(vehicle, "registration_no", None) or "Polestar 2")
        model = getattr(vehicle, "model_name", None) or "Polestar 2"
        pub(mqtt_client, f"{base}/model", model)

        for kind in STREAMS:
            stream_tasks.append(asyncio.create_task(
                stream_worker(vehicle, mqtt_client, kind, base),
                name=f"stream-{kind}",
            ))
        if stream_tasks:
            _LOGGER.info("Started live streams: %s", ", ".join(STREAMS))

        while True:
            await poll_once(vehicle, mqtt_client, http, base)
            _LOGGER.info("Sleeping %d seconds until next poll...", POLL_INTERVAL)
            await asyncio.sleep(POLL_INTERVAL)
    finally:
        for task in stream_tasks:
            task.cancel()
        if stream_tasks:
            await asyncio.gather(*stream_tasks, return_exceptions=True)
        try:
            await api.close()
        except Exception:
            pass


async def main() -> None:
    if not POLESTAR_EMAIL or not POLESTAR_PASSWORD:
        raise RuntimeError("POLESTAR_USERNAME and POLESTAR_PASSWORD must be set")

    mqtt_client = mqtt_connect()

    async with aiohttp.ClientSession() as http:
        while True:
            try:
                await run_session(mqtt_client, http)
            except AuthError as e:
                _LOGGER.error("Authentication failed: %s", e)
                pub(mqtt_client, "polestar/api_status", "Auth-Fehler")
                _LOGGER.info("Retrying auth in %d seconds", AUTH_RETRY_SECONDS)
                await asyncio.sleep(AUTH_RETRY_SECONDS)
            except (ApiError, NetworkError) as e:
                _LOGGER.error("API error: %s", e)
                status = getattr(e, "status_code", None)
                pub(mqtt_client, "polestar/api_status",
                    f"HTTP {status}" if status else "API-Fehler")
                await asyncio.sleep(ERROR_RETRY_SECONDS)
            except PolestarError as e:
                _LOGGER.error("Polestar error: %s", e)
                pub(mqtt_client, "polestar/api_status", "API-Fehler")
                await asyncio.sleep(ERROR_RETRY_SECONDS)
            except Exception as e:
                _LOGGER.exception("Unexpected error: %s", e)
                pub(mqtt_client, "polestar/api_status", "Unbekannter Fehler")
                await asyncio.sleep(ERROR_RETRY_SECONDS)


if __name__ == "__main__":
    asyncio.run(main())
