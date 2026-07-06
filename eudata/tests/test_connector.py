import pytest

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from connector import _normalize_max_current

def test_normalize_max_current():
    # test float parsable values
    assert _normalize_max_current("16.0") == "16.0"
    assert _normalize_max_current("16") == "16"
    assert _normalize_max_current("8") == "8"
    assert _normalize_max_current("0") == "0"
    assert _normalize_max_current("-1.5") == "-1.5"

    # test enum values mapped in _MAX_CURRENT_MAP
    assert _normalize_max_current("max_charge_current_ac_maximum") == "16"
    assert _normalize_max_current("max_charge_current_ac_reduced") == "8"

    # test enum values with case insensitivity
    assert _normalize_max_current("MAX_CHARGE_CURRENT_AC_MAXIMUM") == "16"
    assert _normalize_max_current("Max_Charge_Current_AC_Reduced") == "8"

    # test unmapped values
    assert _normalize_max_current("invalid") is None
    assert _normalize_max_current("unknown") is None
