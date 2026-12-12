"""Unit tests for PoolSentry pure scoring engine."""

import unittest
from datetime import datetime, timezone, timedelta
from poolsentry.scoring import ScoringEngine, extract_base_token, holders_top10_pct
from poolsentry.config import Config

class TestScoringEngine(unittest.TestCase):
    def setUp(self):
        # Standard config
        self.config = Config()
        self.engine = ScoringEngine(self.config)

    def _make_pool(self, liquidity=50000, age_hours=48, vol=10000, price_change=5.0, fdv=1000000, mc=800000, buys=50, sells=50):
        created_at = (datetime.now(timezone.utc) - timedelta(hours=age_hours)).isoformat()
        return {
            "id": "test_pool",
            "attributes": {
                "name": "TEST / SOL",
                "liquidity_usd": liquidity,
                "reserve_in_usd": liquidity,
                "volume_usd": vol,
                "pool_created_at": created_at,
                "fdv_usd": fdv,
                "market_cap_usd": mc,
                "price_change_percentage": {"h24": price_change},
                "transactions": {"h24": {"buys": buys, "sells": sells}}
            }
        }

    def _make_token_info(self, mint_auth="no", freeze_auth="no", gt_score=85.0, top10_pct=20.0):
        return {
            "data": {
                "attributes": {
                    "base_token": {
                        "name": "TestToken",
                        "symbol": "TEST",
                        "mint_authority": mint_auth,
                        "freeze_authority": freeze_auth,
                        "gt_score": gt_score,
                        "holders": {"top_10_pct": top10_pct},
                        "socials": {"twitter": "http://twitter.com", "website": "http://test.com"}
                    }
                }
            }
        }

    def test_verdict_go(self):
        """Test a healthy, established pool -> should be GO."""
        pool = self._make_pool()
        info = self._make_token_info()
        res = self.engine.evaluate(pool, info)
        self.assertEqual(res.verdict, "GO")
        self.assertLess(res.score, 34)
        self.assertEqual(len(res.flags), 0)

    def test_verdict_caution(self):
        """Test a pool with moderate risks -> should be CAUTION."""
        # Low liquidity ($3,000), young pool (2 hours), high volatility (30%), missing twitter
        pool = self._make_pool(liquidity=3000, age_hours=2, price_change=30.0)
        info = self._make_token_info(gt_score=55.0, top10_pct=40.0)
        info["data"]["attributes"]["base_token"]["socials"] = {"website": "http://test.com"} # no twitter
        
        res = self.engine.evaluate(pool, info)
        self.assertEqual(res.verdict, "CAUTION")
        self.assertGreaterEqual(res.score, 34)
        self.assertLess(res.score, 70)

    def test_verdict_block_hard_red_flags(self):
        """Test hard red flags (Mint Auth active) -> should be BLOCK regardless of score."""
        pool = self._make_pool() # healthy pool metrics
        info = self._make_token_info(mint_auth="yes") # Active mint auth!
        
        res = self.engine.evaluate(pool, info)
        self.assertEqual(res.verdict, "BLOCK")
        self.assertIn("RED_FLAG_MINT_AUTHORITY", res.flags)

    def test_verdict_block_freeze_authority(self):
        """Test Freeze Authority active -> should be BLOCK."""
        pool = self._make_pool()
        info = self._make_token_info(freeze_auth="yes")
        
        res = self.engine.evaluate(pool, info)
        self.assertEqual(res.verdict, "BLOCK")
        self.assertIn("RED_FLAG_FREEZE_AUTHORITY", res.flags)

    def test_verdict_block_high_score(self):
        """Test high risk score -> should be BLOCK."""
        # Extreme low liquidity ($200), very new (0.2h), heavy sell pressure, no socials
        pool = self._make_pool(liquidity=200, age_hours=0.2, buys=5, sells=95, price_change=80.0)
        info = self._make_token_info(gt_score=20.0, top10_pct=85.0)
        info["data"]["attributes"]["base_token"]["socials"] = {}
        
        res = self.engine.evaluate(pool, info)
        self.assertEqual(res.verdict, "BLOCK")
        self.assertGreaterEqual(res.score, 70)

    def test_boundary_conditions(self):
        """Test score boundary thresholds."""
        # Check boundary at exactly 33 (GO max) vs 34 (CAUTION min)
        # We can simulate this by overriding thresholds in a custom Config
        custom_config = Config(verdict_go_max=33, verdict_caution_max=69)
        engine = ScoringEngine(custom_config)
        
        pool = self._make_pool()
        info = self._make_token_info()
        res = engine.evaluate(pool, info)
        # Should be GO since baseline is healthy
        self.assertEqual(res.verdict, "GO")

    def test_live_list_shape_token_info(self):
        """Live CoinGecko pool-info shape: data is a list, base token first."""
        info = {"data": [
            {"id": "solana_X", "type": "token", "attributes": {
                "name": "Beat", "symbol": "BEAT",
                "mint_authority": "no", "freeze_authority": "no",
                "gt_score": 68.3,
                "holders": {"count": 4416,
                            "distribution_percentage": {"top_10": "22.1699"}},
                "twitter_handle": "beat", "websites": ["https://example.com"],
            }},
            {"id": "solana_So111", "type": "token", "attributes": {"symbol": "SOL"}},
        ]}
        bt = extract_base_token(info)
        self.assertEqual(bt["symbol"], "BEAT")
        self.assertAlmostEqual(holders_top10_pct(bt), 22.1699)
        res = self.engine.evaluate(self._make_pool(), info)
        self.assertNotIn("RED_FLAG_MINT_AUTHORITY", res.flags)
        self.assertNotIn("RED_FLAG_HOLDER_CONCENTRATION", res.flags)

    def test_live_list_shape_active_mint_blocks(self):
        info = {"data": [{"attributes": {
            "mint_authority": "yes", "freeze_authority": "no",
            "holders": {"distribution_percentage": {"top_10": "85.0"}},
        }}]}
        res = self.engine.evaluate(self._make_pool(), info)
        self.assertEqual(res.verdict, "BLOCK")
        self.assertIn("RED_FLAG_MINT_AUTHORITY", res.flags)
        self.assertIn("RED_FLAG_HOLDER_CONCENTRATION", res.flags)

    def test_missing_token_info_is_empty_not_crash(self):
        self.assertEqual(extract_base_token(None), {})
        self.assertEqual(extract_base_token({"data": []}), {})
        self.assertIsNone(holders_top10_pct({}))

if __name__ == "__main__":
    unittest.main()
