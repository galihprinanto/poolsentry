"""PoolSentry configuration — reads from environment, no hardcoded secrets."""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Config:
    """Runtime configuration loaded from environment variables."""

    # API
    api_key: str = ""
    demo_mode: bool = False
    api_base: str = "https://pro-api.coingecko.com/api/v3"
    demo_api_base: str = "https://api.coingecko.com/api/v3"
    # GeckoTerminal public API (CoinGecko product, no key required)
    geckoterminal_api_base: str = "https://api.geckoterminal.com/api/v2"

    # Network
    network: str = "solana"

    # Scoring thresholds
    liquidity_green_usd: float = 10_000.0
    liquidity_yellow_usd: float = 1_000.0
    pool_age_green_hours: float = 24.0
    pool_age_yellow_hours: float = 1.0
    holder_conc_yellow_pct: float = 30.0
    holder_conc_red_pct: float = 60.0
    fdv_mc_ratio_yellow: float = 5.0
    fdv_mc_ratio_red: float = 20.0
    price_change_yellow_pct: float = 25.0
    price_change_red_pct: float = 50.0
    volume_to_liq_yellow: float = 50.0
    volume_to_liq_red: float = 200.0
    gt_score_yellow: float = 60.0
    gt_score_red: float = 40.0

    # Weights (sum = 100)
    w_liquidity: int = 25
    w_pool_age: int = 15
    w_vol_to_liq: int = 15
    w_volatility: int = 10
    w_fdv_mc: int = 10
    w_buy_sell: int = 10
    w_gt_score: int = 10
    w_metadata: int = 5

    # Verdict thresholds
    verdict_go_max: int = 33
    verdict_caution_max: int = 69

    # Decision log
    decision_log_path: str = "logs/decisions.jsonl"

    # Demo data
    demo_pools_count: int = 6


def load_config() -> Config:
    """Load configuration from environment variables."""
    api_key = os.getenv("COINGECKO_API_KEY", "").strip()
    demo_mode = os.getenv("POOLSENTRY_DEMO", "").lower() in ("1", "true", "yes")

    api_base = os.getenv("CG_API_BASE", "").strip()
    demo_api_base = os.getenv("CG_DEMO_API_BASE", "").strip()
    geckoterminal_api_base = os.getenv("GT_API_BASE", "").strip()

    return Config(
        api_key=api_key,
        demo_mode=demo_mode,
        api_base=api_base or Config.api_base,
        demo_api_base=demo_api_base or Config.demo_api_base,
        geckoterminal_api_base=geckoterminal_api_base or Config.geckoterminal_api_base,
    )


# Global config instance
CONFIG = load_config()