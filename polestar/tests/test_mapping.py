"""Mapping tests against real unofficial-polestar-api model objects.

These run without a car: they build the library's dataclasses directly and
assert the resulting MQTT topics, so the suffix contract with catcher and
dashboard is verified before delivery day.

Run: pip install unofficial-polestar-api pytest && pytest polestar/tests/
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mapping  # noqa: E402
from polestar_api.models import (  # noqa: E402
    Availability, AvailabilityStatus, Battery, ConnectivityInfo,
    ConnectivityStatus, Coordinate, Location, OdometerStatus, Timestamp,
    UsageMode, WeatherReport,
)
from polestar_api.models.battery import (  # noqa: E402
    ChargerConnectionStatus, ChargerPowerStatus, ChargingStatus, ChargingType,
)

VIN = "YSMVSFER4VL513398"
BASE = f"polestar/vehicles/{VIN}"


def make_battery(**overrides):
    defaults = dict(
        timestamp=Timestamp(seconds=1756000000, nanos=0),
        charge_level=80.0,
        avg_consumption=17.5,
        range_km=350.0,
        time_to_full=0,
        charger_connection_status=ChargerConnectionStatus.DISCONNECTED,
        charging_status=ChargingStatus.IDLE,
        range_miles=217.0,
        time_to_target=0,
        power_watts=0,
        current_amps=0,
        avg_consumption_auto=0.0,
        avg_consumption_since_charge=16.0,
        total_consumption_wh=0.0,
        total_consumption_wh_auto=0.0,
        total_consumption_wh_since_charge=0.0,
        charging_type=ChargingType.NONE,
        voltage_volts=0,
        time_to_min_soc=0,
        consumption_wh_manual=0.0,
        consumption_wh_auto=0.0,
        consumption_wh_since_charge=0.0,
        consumption_pct_manual=0.0,
        consumption_pct_auto=0.0,
        consumption_pct_since_charge=0.0,
        charger_power_status=ChargerPowerStatus.NO_POWER,
    )
    defaults.update(overrides)
    return Battery(**defaults)


def test_battery_idle_maps_to_off():
    t = mapping.battery_topics(BASE, make_battery())
    assert t[f"{BASE}/drives/primary/level"] == 80.0
    assert t[f"{BASE}/drives/primary/range"] == 350.0
    assert t[f"{BASE}/charging/state"] == "off"
    assert t[f"{BASE}/charging/state_raw"] == "idle"
    assert t[f"{BASE}/charging/type"] == "none"
    assert f"{BASE}/charging/estimated_date_reached" not in t


def test_battery_charging_ac():
    b = make_battery(
        charging_status=ChargingStatus.CHARGING,
        charging_type=ChargingType.AC,
        charger_connection_status=ChargerConnectionStatus.CONNECTED,
        power_watts=-11000,  # sign unknown — mapping must normalize to positive
        current_amps=16,
        voltage_volts=230,
        time_to_full=90,
    )
    t = mapping.battery_topics(BASE, b)
    assert t[f"{BASE}/charging/state"] == "charging"
    assert t[f"{BASE}/charging/power"] == 11.0
    assert t[f"{BASE}/charging/type"] == "ac"
    assert t[f"{BASE}/charging/settings/charge_type"] == "ac"
    assert t[f"{BASE}/charging/connector"] == "connected"
    assert t[f"{BASE}/charging/time_to_full_minutes"] == 90
    assert f"{BASE}/charging/estimated_date_reached" in t


def test_battery_smart_charging_counts_as_charging():
    b = make_battery(charging_status=ChargingStatus.SMART_CHARGING,
                     charging_type=ChargingType.DC, power_watts=120000)
    t = mapping.battery_topics(BASE, b)
    assert t[f"{BASE}/charging/state"] == "charging"
    assert t[f"{BASE}/charging/power"] == 120.0
    assert t[f"{BASE}/charging/type"] == "dc"


def test_odometer_published_in_km():
    o = OdometerStatus(
        timestamp=Timestamp(seconds=1756000000, nanos=0),
        odometer_meters=12345678,
        trip_meter_manual_km=42.5,
        trip_meter_automatic_km=7.1,
    )
    t = mapping.odometer_topics(BASE, o)
    assert t[f"{BASE}/odometer"] == 12345.7
    assert t[f"{BASE}/trip/manual_km"] == 42.5


def test_location_with_fix():
    loc = Location(
        timestamp=Timestamp(seconds=1756000000, nanos=0),
        coordinate=Coordinate(longitude=16.3738, latitude=48.2082),
        altitude=170, heading=90, speed=0,
    )
    t = mapping.location_topics(BASE, loc)
    assert t[f"{BASE}/location/lat"] == 48.2082
    assert t[f"{BASE}/location/lon"] == 16.3738
    assert t[f"{BASE}/location/timestamp"].startswith("2025-08-2")


def test_location_zero_coordinate_dropped():
    loc = Location(timestamp=None,
                   coordinate=Coordinate(longitude=0.0, latitude=0.0),
                   altitude=0, heading=0, speed=0)
    t = mapping.location_topics(BASE, loc)
    assert f"{BASE}/location/lat" not in t
    assert f"{BASE}/location/lon" not in t


def test_parked_location_uses_own_prefix():
    loc = Location(timestamp=None,
                   coordinate=Coordinate(longitude=16.0, latitude=48.0),
                   altitude=0, heading=0, speed=0)
    t = mapping.location_topics(BASE, loc, parked=True)
    assert t[f"{BASE}/parked_location/lat"] == 48.0
    assert f"{BASE}/parked_location/speed" not in t


def test_connectivity_reachable():
    from polestar_api.models import NetworkType, SignalStrength
    c = ConnectivityInfo(
        status=ConnectivityStatus.CONNECTED, updated_timestamp=None,
        network_type=NetworkType(0), signal_strength=SignalStrength(0),
    )
    t = mapping.connectivity_topics(BASE, VIN, c)
    assert t[f"{BASE}/garage/{VIN}/connection_state"] == "reachable"


def test_vehicle_state_driving_beats_charging():
    t = mapping.vehicle_state_topic(BASE, VIN, "charging", "DRIVING", 50)
    assert t[f"{BASE}/garage/{VIN}/state"] == "driving"


def test_vehicle_state_parked_default():
    t = mapping.vehicle_state_topic(BASE, VIN, "off", "INACTIVE", 0)
    assert t[f"{BASE}/garage/{VIN}/state"] == "parked"


def test_vehicle_state_charging():
    t = mapping.vehicle_state_topic(BASE, VIN, "charging", "INACTIVE", 0)
    assert t[f"{BASE}/garage/{VIN}/state"] == "charging"


def test_weather_outside_temperature():
    w = WeatherReport(timestamp_epoch_millis=0, temperature_celsius=21.5)
    t = mapping.weather_topics(BASE, w)
    assert t[f"{BASE}/outside_temperature"] == 21.5


def test_availability_usage_mode():
    from polestar_api.models import UnavailableReason
    a = Availability(
        timestamp=None,
        availability_status=AvailabilityStatus.AVAILABLE,
        unavailable_reason=UnavailableReason(0),
        usage_mode=UsageMode.DRIVING,
    )
    t = mapping.availability_topics(BASE, a)
    assert t[f"{BASE}/availability/usage_mode"] == "driving"


def test_mapping_survives_garbage_object():
    """A model with missing attributes must yield topics, not exceptions."""
    class Garbage:
        pass
    assert mapping.battery_topics(BASE, Garbage()) == {}
    assert mapping.odometer_topics(BASE, Garbage()) == {}
    assert mapping.location_topics(BASE, Garbage()) == {}
    assert mapping.health_topics(BASE, Garbage()) == {}
    assert mapping.exterior_topics(BASE, Garbage()) == {}
