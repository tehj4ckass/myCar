import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from connector import _normalize_charge_state

def test_normalize_charge_state_charging():
    assert _normalize_charge_state("charge_state_charging") == "charging"
    assert _normalize_charge_state("CHARGE_STATE_CHARGING") == "charging"
    assert _normalize_charge_state("charge_state_charging_hv_battery") == "charging"
    assert _normalize_charge_state("charge_state_conservation_charging") == "charging"
    assert _normalize_charge_state("charge_state_conserving") == "charging"

def test_normalize_charge_state_off():
    assert _normalize_charge_state("charge_state_ready_for_charging") == "off"
    assert _normalize_charge_state("CHARGE_STATE_READY_FOR_CHARGING") == "off"
    assert _normalize_charge_state("charge_state_not_ready_for_charging") == "off"
    assert _normalize_charge_state("charge_state_charge_purpose_reached_conservation") == "off"
    assert _normalize_charge_state("charge_state_charge_purpose_reached_not_charging") == "off"

def test_normalize_charge_state_invalid():
    assert _normalize_charge_state("charge_state_error") == "invalid"
    assert _normalize_charge_state("charge_state_unsupported") == "invalid"

def test_normalize_charge_state_fallback():
    assert _normalize_charge_state("unknown_state") == "unknown_state"
    assert _normalize_charge_state("UNKNOWN_STATE") == "unknown_state"
    assert _normalize_charge_state("12345") == "12345"
    assert _normalize_charge_state("") == ""
