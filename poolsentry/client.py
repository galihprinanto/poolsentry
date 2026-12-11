"""CoinGecko Onchain API client — thin wrapper with retry & demo fallback."""

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional

from .config import CONFIG


@dataclass
class ApiResponse:
    """Normalized API response."""
    data: Any
    source: str  # "live" or "demo"
    status_code: int
    error: Optional[str] = None


class CoinGeckoClient:
    """Client for CoinGecko Onchain (Pro/Demo) API."""

    def __init__(self, config=None):
        self.config = config or CONFIG
        self._session_headers = {}

    def _base_url(self) -> str:
        if self.config.demo_mode:
            return self.config.demo_api_base
        return self.config.api_base

    def _headers(self) -> dict:
        headers = {
            "Accept": "application/json",
            "User-Agent": "PoolSentry/0.1 (+https://github.com/long-tail/poolsentry)",
        }
        if self.config.demo_mode:
            demo_key = os.getenv("CG_DEMO_API_KEY", "").strip()
            if demo_key:
                headers["x-cg-demo-api-key"] = demo_key
        else:
            if self.config.api_key:
                headers["x-cg-pro-api-key"] = self.config.api_key
        return headers

    def _request(self, path: str, params: Optional[dict] = None) -> ApiResponse:
        """Make HTTP GET request with retry/backoff."""
        base = self._base_url()
        url = f"{base}{path}"
        if params:
            query = urllib.parse.urlencode(params)
            url = f"{url}?{query}"

        headers = self._headers()
        req = urllib.request.Request(url, headers=headers)

        max_retries = 3
        backoff = 1.0

        for attempt in range(max_retries):
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    body = resp.read().decode("utf-8")
                    data = json.loads(body) if body else {}
                    return ApiResponse(
                        data=data,
                        source="live",
                        status_code=resp.status,
                    )
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8") if e.fp else ""
                if e.code == 429:  # Rate limited
                    if attempt < max_retries - 1:
                        time.sleep(backoff)
                        backoff *= 2
                        continue
                    return ApiResponse(
                        data=None,
                        source="live",
                        status_code=e.code,
                        error=f"Rate limited: {body}",
                    )
                if e.code == 401:
                    return ApiResponse(
                        data=None,
                        source="live",
                        status_code=e.code,
                        error="Unauthorized: check API key",
                    )
                return ApiResponse(
                    data=None,
                    source="live",
                    status_code=e.code,
                    error=f"HTTP {e.code}: {body}",
                )
            except urllib.error.URLError as e:
                if attempt < max_retries - 1:
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                return ApiResponse(
                    data=None,
                    source="live",
                    status_code=0,
                    error=f"Network error: {e.reason}",
                )
            except json.JSONDecodeError as e:
                return ApiResponse(
                    data=None,
                    source="live",
                    status_code=0,
                    error=f"Invalid JSON: {e}",
                )

        return ApiResponse(
            data=None,
            source="live",
            status_code=0,
            error="Max retries exceeded",
        )

    # ---- Public API methods ----

    def list_trending_pools(
        self,
        network: Optional[str] = None,
        page: int = 1,
        duration: str = "24h",
        include: str = "base_token,quote_token,dex",
        include_gt_community_data: bool = False,
    ) -> ApiResponse:
        """GET /onchain/networks/{network}/trending_pools"""
        net = network or self.config.network
        path = f"/onchain/networks/{net}/trending_pools"
        params = {
            "page": page,
            "duration": duration,
            "include": include,
        }
        if include_gt_community_data:
            params["include_gt_community_data"] = "true"
        return self._request(path, params)

    def list_new_pools(
        self,
        network: Optional[str] = None,
        page: int = 1,
        include: str = "base_token,quote_token,dex",
        include_gt_community_data: bool = False,
    ) -> ApiResponse:
        """GET /onchain/networks/{network}/new_pools"""
        net = network or self.config.network
        path = f"/onchain/networks/{net}/new_pools"
        params = {
            "page": page,
            "include": include,
        }
        if include_gt_community_data:
            params["include_gt_community_data"] = "true"
        return self._request(path, params)

    def get_pool_detail(
        self,
        pool_address: str,
        network: Optional[str] = None,
        include: str = "base_token,quote_token,dex",
        include_volume_breakdown: bool = False,
        include_composition: bool = False,
    ) -> ApiResponse:
        """GET /onchain/networks/{network}/pools/{address}"""
        net = network or self.config.network
        path = f"/onchain/networks/{net}/pools/{pool_address}"
        params = {"include": include}
        if include_volume_breakdown:
            params["include_volume_breakdown"] = "true"
        if include_composition:
            params["include_composition"] = "true"
        return self._request(path, params)

    def get_pool_token_info(
        self,
        pool_address: str,
        network: Optional[str] = None,
    ) -> ApiResponse:
        """GET /onchain/networks/{network}/pools/{pool_address}/info"""
        net = network or self.config.network
        path = f"/onchain/networks/{net}/pools/{pool_address}/info"
        return self._request(path)

    def get_token_info(
        self,
        token_address: str,
        network: Optional[str] = None,
    ) -> ApiResponse:
        """GET /onchain/networks/{network}/tokens/{address}/info"""
        net = network or self.config.network
        path = f"/onchain/networks/{net}/tokens/{token_address}/info"
        return self._request(path)

    def get_top_holders(
        self,
        token_address: str,
        network: Optional[str] = None,
        holders: int = 10,
        include_pnl_details: bool = False,
    ) -> ApiResponse:
        """GET /onchain/networks/{network}/tokens/{address}/top_holders (Analyst+)"""
        net = network or self.config.network
        path = f"/onchain/networks/{net}/tokens/{token_address}/top_holders"
        params = {"holders": str(holders)}
        if include_pnl_details:
            params["include_pnl_details"] = "true"
        return self._request(path, params)


# ---- Demo data (clearly labeled) ----

DEMO_POOLS = [
    {
        "id": "pool_1",
        "type": "pool",
        "attributes": {
            "address": "DEMO_pool_So1111...DEMO1",
            "name": "WIF / SOL",
            "pool_created_at": "2024-01-15T10:00:00Z",
            "fdv_usd": "5000000",
            "market_cap_usd": "4500000",
            "base_token_price_usd": "2.50",
            "quote_token_price_usd": "100.00",
            "price_change_percentage": {
                "m5": "0.5",
                "m15": "1.2",
                "m30": "2.1",
                "h1": "3.5",
                "h6": "5.2",
                "h24": "12.3",
            },
            "liquidity_usd": 1250000,
            "reserve_in_usd": 1250000,
            "transactions": {
                "m5": {"buys": 12, "sells": 8, "buyers": 10, "sellers": 7},
                "m15": {"buys": 45, "sells": 38, "buyers": 35, "sellers": 30},
                "h1": {"buys": 180, "sells": 165, "buyers": 120, "sellers": 110},
                "h24": {"buys": 2500, "sells": 2300, "buyers": 800, "sellers": 750},
            },
            "volume_usd": "1250000",
        },
        "relationships": {
            "base_token": {"data": {"id": "token_wif", "type": "token"}},
            "quote_token": {"data": {"id": "token_sol", "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    },
    {
        "id": "pool_2",
        "type": "pool",
        "attributes": {
            "address": "DEMO_pool_So1111...DEMO2",
            "name": "BONK / SOL",
            "pool_created_at": "2024-06-20T14:30:00Z",
            "fdv_usd": "80000000",
            "market_cap_usd": "75000000",
            "base_token_price_usd": "0.000025",
            "quote_token_price_usd": "145.00",
            "price_change_percentage": {
                "m5": "-0.2",
                "m15": "-0.8",
                "m30": "-1.5",
                "h1": "-2.1",
                "h6": "-3.8",
                "h24": "-8.4",
            },
            "liquidity_usd": 8500000,
            "reserve_in_usd": 8500000,
            "transactions": {
                "m5": {"buys": 25, "sells": 30, "buyers": 20, "sellers": 24},
                "m15": {"buys": 95, "sells": 110, "buyers": 70, "sellers": 85},
                "h1": {"buys": 400, "sells": 480, "buyers": 280, "sellers": 320},
                "h24": {"buys": 5200, "sells": 6100, "buyers": 1800, "sellers": 2100},
            },
            "volume_usd": "8500000",
        },
        "relationships": {
            "base_token": {"data": {"id": "token_bonk", "type": "token"}},
            "quote_token": {"data": {"id": "token_sol", "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    },
    {
        "id": "pool_3",
        "type": "pool",
        "attributes": {
            "address": "DEMO_pool_So1111...DEMO3",
            "name": "NEWMEME / SOL",
            "pool_created_at": "2024-12-10T08:00:00Z",
            "fdv_usd": "150000",
            "market_cap_usd": None,
            "base_token_price_usd": "0.00015",
            "quote_token_price_usd": "100.00",
            "price_change_percentage": {
                "m5": "45.2",
                "m15": "120.5",
                "m30": "280.0",
                "h1": "450.0",
                "h6": "600.0",
                "h24": "800.0",
            },
            "liquidity_usd": 15000,
            "reserve_in_usd": 15000,
            "transactions": {
                "m5": {"buys": 8, "sells": 0, "buyers": 6, "sellers": 0},
                "m15": {"buys": 22, "sells": 1, "buyers": 18, "sellers": 1},
                "h1": {"buys": 65, "sells": 3, "buyers": 50, "sellers": 3},
                "h24": {"buys": 180, "sells": 12, "buyers": 120, "sellers": 10},
            },
            "volume_usd": "15000",
        },
        "relationships": {
            "base_token": {"data": {"id": "token_newmeme", "type": "token"}},
            "quote_token": {"data": {"id": "token_sol", "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    },
    {
        "id": "pool_4",
        "type": "pool",
        "attributes": {
            "address": "DEMO_pool_So1111...DEMO4",
            "name": "JUP / SOL",
            "pool_created_at": "2024-02-15T12:00:00Z",
            "fdv_usd": "2500000000",
            "market_cap_usd": "1800000000",
            "base_token_price_usd": "0.85",
            "quote_token_price_usd": "105.00",
            "price_change_percentage": {
                "m5": "0.1",
                "m15": "-0.3",
                "m30": "0.8",
                "h1": "1.2",
                "h6": "-0.5",
                "h24": "3.1",
            },
            "liquidity_usd": 45000000,
            "reserve_in_usd": 45000000,
            "transactions": {
                "m5": {"buys": 40, "sells": 38, "buyers": 35, "sellers": 33},
                "m15": {"buys": 150, "sells": 145, "buyers": 120, "sellers": 115},
                "h1": {"buys": 600, "sells": 580, "buyers": 420, "sellers": 410},
                "h24": {"buys": 8500, "sells": 8200, "buyers": 3200, "sellers": 3100},
            },
            "volume_usd": "45000000",
        },
        "relationships": {
            "base_token": {"data": {"id": "token_jup", "type": "token"}},
            "quote_token": {"data": {"id": "token_sol", "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    },
    {
        "id": "pool_5",
        "type": "pool",
        "attributes": {
            "address": "DEMO_pool_So1111...DEMO5",
            "name": "RENDER / SOL",
            "pool_created_at": "2024-03-01T09:00:00Z",
            "fdv_usd": "1200000000",
            "market_cap_usd": "900000000",
            "base_token_price_usd": "6.50",
            "quote_token_price_usd": "102.00",
            "price_change_percentage": {
                "m5": "-0.5",
                "m15": "-1.2",
                "m30": "-2.8",
                "h1": "-4.5",
                "h6": "-6.2",
                "h24": "-15.3",
            },
            "liquidity_usd": 22000000,
            "reserve_in_usd": 22000000,
            "transactions": {
                "m5": {"buys": 18, "sells": 28, "buyers": 15, "sellers": 22},
                "m15": {"buys": 70, "sells": 110, "buyers": 55, "sellers": 85},
                "h1": {"buys": 280, "sells": 420, "buyers": 200, "sellers": 310},
                "h24": {"buys": 3800, "sells": 5500, "buyers": 1400, "sellers": 2000},
            },
            "volume_usd": "22000000",
        },
        "relationships": {
            "base_token": {"data": {"id": "token_render", "type": "token"}},
            "quote_token": {"data": {"id": "token_sol", "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    },
    {
        "id": "pool_6",
        "type": "pool",
        "attributes": {
            "address": "DEMO_pool_So1111...DEMO6",
            "name": "PYTH / SOL",
            "pool_created_at": "2024-05-10T16:00:00Z",
            "fdv_usd": "350000000",
            "market_cap_usd": "280000000",
            "base_token_price_usd": "0.42",
            "quote_token_price_usd": "110.00",
            "price_change_percentage": {
                "m5": "0.3",
                "m15": "0.8",
                "m30": "1.5",
                "h1": "2.1",
                "h6": "3.8",
                "h24": "8.7",
            },
            "liquidity_usd": 18000000,
            "reserve_in_usd": 18000000,
            "transactions": {
                "m5": {"buys": 22, "sells": 18, "buyers": 18, "sellers": 15},
                "m15": {"buys": 85, "sells": 75, "buyers": 65, "sellers": 58},
                "h1": {"buys": 340, "sells": 310, "buyers": 240, "sellers": 220},
                "h24": {"buys": 4800, "sells": 4500, "buyers": 1800, "sellers": 1700},
            },
            "volume_usd": "18000000",
        },
        "relationships": {
            "base_token": {"data": {"id": "token_pyth", "type": "token"}},
            "quote_token": {"data": {"id": "token_sol", "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    },
]


DEMO_POOL_INFO = {
    "DEMO_pool_So1111...DEMO1": {  # WIF/SOL - GO
        "data": {
            "id": "pool_1",
            "type": "pool_info",
            "attributes": {
                "base_token": {
                    "address": "DEMO_WIF_TOKEN",
                    "name": "dogwifhat",
                    "symbol": "WIF",
                    "image": "https://example.com/wif.png",
                    "socials": {"twitter": "https://twitter.com/dogwifhat", "website": "https://dogwifhat.org"},
                    "description": "WIF is a meme coin on Solana.",
                    "gt_score": 78.5,
                    "gt_score_details": {"pool": 20, "transaction": 25, "creation": 15, "info": 10, "holders": 8.5},
                    "mint_authority": "no",
                    "freeze_authority": "no",
                    "holders": {"top_10_pct": 18.5, "total_holders": 45000},
                },
                "quote_token": {
                    "address": "So11111111111111111111111111111111111111112",
                    "name": "Wrapped SOL",
                    "symbol": "wSOL",
                    "gt_score": 99.0,
                    "mint_authority": "no",
                    "freeze_authority": "no",
                },
            },
        }
    },
    "DEMO_pool_So1111...DEMO2": {  # BONK/SOL - GO
        "data": {
            "id": "pool_2",
            "type": "pool_info",
            "attributes": {
                "base_token": {
                    "address": "DEMO_BONK_TOKEN",
                    "name": "Bonk",
                    "symbol": "BONK",
                    "gt_score": 82.0,
                    "gt_score_details": {"pool": 22, "transaction": 28, "creation": 12, "info": 10, "holders": 10},
                    "mint_authority": "no",
                    "freeze_authority": "no",
                    "holders": {"top_10_pct": 22.0, "total_holders": 680000},
                },
                "quote_token": {
                    "address": "So11111111111111111111111111111111111111112",
                    "gt_score": 99.0,
                    "mint_authority": "no",
                    "freeze_authority": "no",
                },
            },
        }
    },
    "DEMO_pool_So1111...DEMO3": {  # NEWMEME/SOL - BLOCK (honeypot-like)
        "data": {
            "id": "pool_3",
            "type": "pool_info",
            "attributes": {
                "base_token": {
                    "address": "DEMO_NEWMEME_TOKEN",
                    "name": "NewMeme",
                    "symbol": "NEWMEME",
                    "gt_score": 12.0,
                    "gt_score_details": {"pool": 0, "transaction": 5, "creation": 0, "info": 2, "holders": 5},
                    "mint_authority": "yes",
                    "freeze_authority": "yes",
                    "holders": {"top_10_pct": 85.0, "total_holders": 45},
                },
                "quote_token": {
                    "address": "So11111111111111111111111111111111111111112",
                    "gt_score": 99.0,
                },
            },
        }
    },
    "DEMO_pool_So1111...DEMO4": {  # JUP/SOL - GO
        "data": {
            "id": "pool_4",
            "type": "pool_info",
            "attributes": {
                "base_token": {
                    "address": "DEMO_JUP_TOKEN",
                    "name": "Jupiter",
                    "symbol": "JUP",
                    "gt_score": 91.0,
                    "gt_score_details": {"pool": 25, "transaction": 30, "creation": 15, "info": 12, "holders": 9},
                    "mint_authority": "no",
                    "freeze_authority": "no",
                    "holders": {"top_10_pct": 15.0, "total_holders": 320000},
                },
                "quote_token": {
                    "address": "So11111111111111111111111111111111111111112",
                    "gt_score": 99.0,
                    "mint_authority": "no",
                    "freeze_authority": "no",
                },
            },
        }
    },
    "DEMO_pool_So1111...DEMO5": {  # RENDER/SOL - CAUTION (sell pressure)
        "data": {
            "id": "pool_5",
            "type": "pool_info",
            "attributes": {
                "base_token": {
                    "address": "DEMO_RENDER_TOKEN",
                    "name": "Render",
                    "symbol": "RENDER",
                    "gt_score": 65.0,
                    "gt_score_details": {"pool": 18, "transaction": 20, "creation": 10, "info": 8, "holders": 9},
                    "mint_authority": "no",
                    "freeze_authority": "no",
                    "holders": {"top_10_pct": 35.0, "total_holders": 180000},
                },
                "quote_token": {
                    "address": "So11111111111111111111111111111111111111112",
                    "gt_score": 99.0,
                },
            },
        }
    },
    "DEMO_pool_So1111...DEMO6": {  # PYTH/SOL - GO
        "data": {
            "id": "pool_6",
            "type": "pool_info",
            "attributes": {
                "base_token": {
                    "address": "DEMO_PYTH_TOKEN",
                    "name": "Pyth Network",
                    "symbol": "PYTH",
                    "gt_score": 88.0,
                    "gt_score_details": {"pool": 22, "transaction": 26, "creation": 14, "info": 11, "holders": 15},
                    "mint_authority": "no",
                    "freeze_authority": "no",
                    "holders": {"top_10_pct": 20.0, "total_holders": 250000},
                },
                "quote_token": {
                    "address": "So11111111111111111111111111111111111111112",
                    "gt_score": 99.0,
                },
            },
        }
    },
}


def fetch_demo_pools(source: str = "trending") -> ApiResponse:
    """Return demo pool list."""
    return ApiResponse(
        data={"data": DEMO_POOLS[:CONFIG.demo_pools_count]},
        source="demo",
        status_code=200,
    )


def fetch_demo_pool_detail(pool_address: str) -> ApiResponse:
    """Return demo pool detail."""
    for pool in DEMO_POOLS:
        if pool["attributes"]["address"] == pool_address:
            return ApiResponse(data={"data": pool}, source="demo", status_code=200)
    return ApiResponse(data=None, source="demo", status_code=404, error="Demo pool not found")


def fetch_demo_pool_info(pool_address: str) -> ApiResponse:
    """Return demo pool token info."""
    if pool_address in DEMO_POOL_INFO:
        return ApiResponse(data=DEMO_POOL_INFO[pool_address], source="demo", status_code=200)
    return ApiResponse(data=None, source="demo", status_code=404, error="Demo pool info not found")


# Import urllib.parse at module level
import urllib.parse
import os