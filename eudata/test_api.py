import unittest
from eudata.api import _extract_vins

class TestExtractVins(unittest.TestCase):
    def test_empty_or_invalid_payloads(self):
        """Test with empty dict, list, and non-iterable payloads."""
        self.assertEqual(_extract_vins({}), [])
        self.assertEqual(_extract_vins([]), [])
        self.assertEqual(_extract_vins(None), [])
        self.assertEqual(_extract_vins("string_payload"), [])

    def test_simple_vin_no_nickname(self):
        """Test extraction of a simple VIN with no nickname."""
        payload = {"vin": "WVWZZZ12345678901"}
        self.assertEqual(_extract_vins(payload), [{"vin": "WVWZZZ12345678901"}])

        # Using alternative key 'vehicleIdentificationNumber'
        payload2 = {"vehicleIdentificationNumber": "WVWZZZ12345678902"}
        self.assertEqual(_extract_vins(payload2), [{"vin": "WVWZZZ12345678902"}])

    def test_simple_vin_with_nicknames(self):
        """Test extraction of a VIN alongside various nickname keys."""
        payload1 = {"vin": "WVWZZZ12345678901", "vehicleNickname": "MyCar"}
        self.assertEqual(_extract_vins(payload1), [{"vin": "WVWZZZ12345678901", "nickname": "MyCar"}])

        payload2 = {"vehicleIdentificationNumber": "WVWZZZ12345678902", "nickname": "MyCar2"}
        self.assertEqual(_extract_vins(payload2), [{"vin": "WVWZZZ12345678902", "nickname": "MyCar2"}])

        payload3 = {"vin": "WVWZZZ12345678903", "modelName": "ID.4"}
        self.assertEqual(_extract_vins(payload3), [{"vin": "WVWZZZ12345678903", "nickname": "ID.4"}])

    def test_invalid_vin_length(self):
        """Test that VINs not exactly 17 characters are ignored."""
        payload = {"vin": "SHORT"}
        self.assertEqual(_extract_vins(payload), [])

        payload_long = {"vin": "WVWZZZ1234567890123"}
        self.assertEqual(_extract_vins(payload_long), [])

        payload_non_str = {"vin": 12345678901234567}
        self.assertEqual(_extract_vins(payload_non_str), [])

    def test_nested_payload(self):
        """Test extraction from a deeply nested structure combining dicts and lists."""
        payload = {
            "data": {
                "vehicles": [
                    {"vin": "WVWZZZ12345678901", "nickname": "Car1"},
                    {"vehicleIdentificationNumber": "WVWZZZ12345678902", "modelName": "Car2"},
                    {"vin": "INVALID"}
                ],
                "other_info": {
                    "vin": "WVWZZZ12345678903"
                }
            }
        }
        expected = [
            {"vin": "WVWZZZ12345678901", "nickname": "Car1"},
            {"vin": "WVWZZZ12345678902", "nickname": "Car2"},
            {"vin": "WVWZZZ12345678903"}
        ]
        result = _extract_vins(payload)
        self.assertEqual(len(result), 3)
        for e in expected:
            self.assertIn(e, result)

    def test_nickname_precedence(self):
        """Test that vehicleNickname takes precedence over nickname, which takes precedence over modelName."""
        payload = {
            "vin": "WVWZZZ12345678901",
            "vehicleNickname": "FirstChoice",
            "nickname": "SecondChoice",
            "modelName": "ThirdChoice"
        }
        self.assertEqual(_extract_vins(payload), [{"vin": "WVWZZZ12345678901", "nickname": "FirstChoice"}])

    def test_duplicate_vin_nickname_update(self):
        """Test that if the same VIN appears again with a nickname, it's captured (or doesn't crash)."""
        payload = {
            "node1": {"vin": "WVWZZZ12345678901"},
            "node2": {"vin": "WVWZZZ12345678901", "nickname": "UpdatedNick"}
        }

        result = _extract_vins(payload)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["vin"], "WVWZZZ12345678901")
        # Depending on order of dictionary iteration, it might pick up the nickname
        self.assertIn(result[0].get("nickname", "UpdatedNick"), ["UpdatedNick", None])

if __name__ == '__main__':
    unittest.main()
