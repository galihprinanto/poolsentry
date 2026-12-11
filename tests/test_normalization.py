import unittest
from poolsentry.client import normalize_pool_attributes

class TestNormalization(unittest.TestCase):
    def test_normalize_dict_volume(self):
        attr = {
            "name": "TEST / SOL",
            "volume_usd": {"h24": "12345.67", "h6": "5000"}
        }
        normalized = normalize_pool_attributes(attr)
        self.assertEqual(normalized["volume_usd"], 12345.67)

    def test_normalize_price_change(self):
        attr = {
            "price_change_percentage": {"h24": "-12.5", "h6": "-5.0"}
        }
        normalized = normalize_pool_attributes(attr)
        self.assertEqual(normalized["price_change_percentage"], 12.5)

    def test_normalize_already_float(self):
        attr = {
            "liquidity_usd": 1000.0,
            "volume_usd": 500.0
        }
        normalized = normalize_pool_attributes(attr)
        self.assertEqual(normalized["liquidity_usd"], 1000.0)
        self.assertEqual(normalized["volume_usd"], 500.0)

if __name__ == "__main__":
    unittest.main()
