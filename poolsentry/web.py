"""Local web UI for PoolSentry — Python stdlib only (http.server).

Routes:
  GET /                    -> dashboard HTML
  GET /static/...          -> static assets
  GET /api/pools           -> pool list + scores (query: source=trending|new)
  GET /api/pools/<address> -> pool memo (detailed breakdown)
  GET /api/log             -> decision log entries
  GET /api/health          -> mode + attribution info

Safety: read-only against CoinGecko data. No trading, no wallet, no signing.
"""

import json
import os
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .config import CONFIG
from .client import PoolSentryClient
from .scoring import ScoringEngine, extract_base_token, holders_top10_pct

STATIC_DIR = os.path.join(os.path.dirname(__file__), "web", "static")

SOURCE_LABELS = {
    "live_pro": "CoinGecko Pro API (live)",
    "live_geckoterminal": "GeckoTerminal public API (live)",
    "demo": "DEMO DATA",
}


def source_label(source: str) -> str:
    """Get human-readable source label."""
    return SOURCE_LABELS.get(source, source)


def _safe_float(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _pool_to_public(pool: dict) -> dict:
    """Normalize one pool record for the UI."""
    attr = pool.get("attributes", {})
    # Handle both dict (raw API) and float (normalized) for price_change_percentage
    pcp = attr.get("price_change_percentage", {})
    if isinstance(pcp, dict):
        price_change_h24 = _safe_float(pcp.get("h24"))
    else:
        price_change_h24 = _safe_float(pcp)
    return {
        "id": pool.get("id"),
        "address": attr.get("address"),
        "name": attr.get("name", "Unknown"),
        "created_at": attr.get("pool_created_at"),
        "fdv_usd": _safe_float(attr.get("fdv_usd")),
        "market_cap_usd": _safe_float(attr.get("market_cap_usd")),
        "liquidity_usd": _safe_float(attr.get("reserve_in_usd", attr.get("liquidity_usd"))),
        "volume_usd": _safe_float(attr.get("volume_usd")),
        "price_change_h24": price_change_h24,
    }


def _read_log(limit: int = 100):
    if not os.path.exists(CONFIG.decision_log_path):
        return []
    with open(CONFIG.decision_log_path, "r") as f:
        lines = [l for l in f.read().splitlines() if l.strip()]
    return [json.loads(l) for l in lines[-limit:]][::-1]


def _api_pools(source: str):
    client = PoolSentryClient()
    if source == "trending":
        resp = client.list_trending_pools()
    else:
        resp = client.list_new_pools()

    out = {
        "source": resp.source,
        "source_label": source_label(resp.source),
        "data_by": source_label(resp.source),
        "network": CONFIG.network,
        "pools": [],
    }
    if resp.error:
        out["error"] = resp.error
        return out

    engine = ScoringEngine()
    for p in resp.data.get("data", []):
        pub = _pool_to_public(p)
        res = engine.evaluate(p)
        pub["score"] = res.score
        pub["verdict"] = res.verdict
        out["pools"].append(pub)
    return out


def _api_pool(address: str):
    client = PoolSentryClient()
    pool_resp = client.get_pool_detail(address)
    info_resp = client.get_pool_token_info(address)

    out = {"source": pool_resp.source, "data_by": source_label(pool_resp.source)}
    if pool_resp.error:
        out["error"] = pool_resp.error
        return out

    pool_data = pool_resp.data.get("data", {})
    info_data = info_resp.data if info_resp.data else None
    engine = ScoringEngine()
    res = engine.evaluate(pool_data, info_data)

    attr = pool_data.get("attributes", {})
    out["pool"] = _pool_to_public(pool_data)
    out["score"] = res.score
    out["verdict"] = res.verdict
    out["flags"] = res.flags
    out["breakdown"] = res.breakdown
    out["reasons"] = res.reasons

    # Token security (from pool info / demo info)
    base_token = extract_base_token(info_data)
    out["token_security"] = {
        "name": base_token.get("name"),
        "symbol": base_token.get("symbol"),
        "mint_authority": base_token.get("mint_authority"),
        "freeze_authority": base_token.get("freeze_authority"),
        "gt_score": base_token.get("gt_score"),
        "holders_top10_pct": holders_top10_pct(base_token),
        "holders_count": (base_token.get("holders") or {}).get("count"),
        "developer_holding_pct": base_token.get("developer_holding_percentage"),
        "is_honeypot": base_token.get("is_honeypot"),
        "socials": base_token.get("socials", {}),
    }
    return out


class PoolSentryHandler(BaseHTTPRequestHandler):
    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, path, status=200):
        with open(os.path.join(STATIC_DIR, path), "rb") as f:
            body = f.read()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)

        if url.path == "/" or url.path == "/index.html":
            self._send_html("index.html")
        elif url.path == "/healthz":
            self._send_json({"ok": True})
        elif url.path == "/api/health":
            src = "CoinGecko Pro API (live)" if (CONFIG.api_key and not CONFIG.demo_mode) else \
                  ("GeckoTerminal public API (live)" if not CONFIG.demo_mode else "DEMO DATA")
            self._send_json({
                "mode": "demo" if CONFIG.demo_mode else "live",
                "network": CONFIG.network,
                "data_by": src,
                "demo_label_required": CONFIG.demo_mode,
            })
        elif url.path == "/api/pools":
            source = (query.get("source", ["trending"])[0]).lower()
            if source not in ("trending", "new"):
                source = "trending"
            self._send_json(_api_pools(source))
        elif url.path.startswith("/api/pools/"):
            address = url.path[len("/api/pools/"):]
            self._send_json(_api_pool(address))
        elif url.path == "/api/log":
            limit = int(query.get("limit", ["100"])[0])
            self._send_json({
                "entries": _read_log(limit),
                "data_by": "local decision log",
            })
        else:
            self._send_json({"error": "Not found"}, status=404)

    def log_message(self, *args):
        pass  # quiet


def run_server(host: str = "127.0.0.1", port: int = 8417):
    server = ThreadingHTTPServer((host, port), PoolSentryHandler)
    mode = "DEMO" if CONFIG.demo_mode else "LIVE"
    print(f"PoolSentry web UI  http://{host}:{port}")
    print(f"Mode: {mode} | Network: {CONFIG.network}")
    if CONFIG.demo_mode:
        print("NOTE: running in DEMO DATA mode — no API key configured.")
    server.serve_forever()


if __name__ == "__main__":
    run_server()