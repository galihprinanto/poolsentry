"""CLI interface for PoolSentry."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import List, Dict, Any

from .config import CONFIG
from .client import PoolSentryClient, fetch_demo_pools, fetch_demo_pool_detail, fetch_demo_pool_info
from .scoring import ScoringEngine, ScoreResult


SOURCE_LABELS = {
    "live_pro": "CoinGecko Pro API (live)",
    "live_geckoterminal": "GeckoTerminal public API (live)",
    "demo": "DEMO DATA",
}


def source_label(source: str) -> str:
    """Get human-readable source label."""
    return SOURCE_LABELS.get(source, source)


def log_decision(pool_id: str, pool_name: str, score_result: ScoreResult, source: str):
    """Append a decision to the JSONL log file."""
    os.makedirs(os.path.dirname(CONFIG.decision_log_path), exist_ok=True)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "pool_id": pool_id,
        "pool_name": pool_name,
        "score": score_result.score,
        "verdict": score_result.verdict,
        "reasons": score_result.reasons[:2],  # Summary
        "source": source,
    }
    with open(CONFIG.decision_log_path, "a") as f:
        f.write(json.dumps(entry) + "\n")


def print_banner():
    """Print the PoolSentry banner."""
    print("=" * 60)
    print("   PoolSentry — Onchain Due Diligence Agent (Solana)")
    print("=" * 60)
    if CONFIG.demo_mode:
        print("   [!] MODE: DEMO (Using Mock Data)")
    else:
        src = "CoinGecko Pro API (live)" if CONFIG.api_key else "GeckoTerminal public API (live)"
        print(f"   Mode: LIVE — Source: {src}")
    print("=" * 60)


def cmd_scout(args):
    """Scout for trending or new pools."""
    client = PoolSentryClient()

    if args.source == "trending":
        resp = client.list_trending_pools()
    else:
        resp = client.list_new_pools()

    if resp.error:
        print(f"Error: {resp.error}")
        return

    pools = resp.data.get("data", [])
    src_label = source_label(resp.source)
    print(f"\nScouting {args.source} pools on {CONFIG.network} (Source: {src_label})\n")
    print(f"{'Pool Name':<20} {'Verdict':<10} {'Score':<5} {'Liquidity':<12}")
    print("-" * 60)

    engine = ScoringEngine()

    for p in pools:
        attr = p.get("attributes", {})
        # Basic scoring for the list view (no token info yet)
        res = engine.evaluate(p)

        # Color-like labels (standard CLI)
        verdict_str = res.verdict
        name = attr.get("name", "Unknown")
        liq = float(attr.get("reserve_in_usd", 0) or attr.get("volume_usd", 0) or 0)

        print(f"{name[:20]:<20} {verdict_str:<10} {res.score:<5} ${liq:,.0f}")

        # Log it
        log_decision(p.get("id"), name, res, resp.source)


def cmd_memo(args):
    """Detailed memo for a specific pool address."""
    client = PoolSentryClient()
    engine = ScoringEngine()

    pool_resp = client.get_pool_detail(args.address)
    info_resp = client.get_pool_token_info(args.address)

    if pool_resp.error:
        print(f"Error fetching pool: {pool_resp.error}")
        return

    pool_data = pool_resp.data.get("data", {})
    res = engine.evaluate(pool_data, info_resp.data if info_resp.data else None)

    attr = pool_data.get("attributes", {})
    print(f"\n[ MEMO: {attr.get('name')} ]")
    print(f"Address: {args.address}")
    print(f"Verdict: {res.verdict} (Score: {res.score}/100)")
    print(f"Data Source: {source_label(pool_resp.source)}")
    print("-" * 40)

    if res.flags:
        print("FLAGS:")
        for f in res.flags:
            print(f"  [!] {f}")
        print("-" * 40)

    print("RISK FACTORS:")
    for key, val in res.breakdown.items():
        score = val.get('score', 0)
        risk_label = "Low" if score < 33 else ("Med" if score < 67 else "High")
        print(f"  - {key:<12}: {risk_label:<5} (Value: {val.get('value', 'N/A')})")

    print("-" * 40)
    print("REASONS:")
    for r in res.reasons:
        print(f"  * {r}")

    print(f"\n[Data by {source_label(pool_resp.source)}]")


def cmd_log(args):
    """View the decision log."""
    if not os.path.exists(CONFIG.decision_log_path):
        print("No log found.")
        return

    print(f"\nDecision Log ({CONFIG.decision_log_path}):\n")
    print(f"{'Time':<20} {'Pool':<20} {'Verdict':<10} {'Score':<5} {'Source'}")
    print("-" * 80)

    with open(CONFIG.decision_log_path, "r") as f:
        lines = f.readlines()
        for line in lines[-args.limit:]:
            entry = json.loads(line)
            ts = entry['timestamp'][:19].replace('T', ' ')
            src = source_label(entry.get('source', 'unknown'))
            print(f"{ts:<20} {entry['pool_name'][:20]:<20} {entry['verdict']:<10} {entry['score']:<5} {src}")


def main():
    parser = argparse.ArgumentParser(description="PoolSentry CLI")
    subparsers = parser.add_subparsers(dest="command")

    scout_parser = subparsers.add_parser("scout", help="Scout for pools")
    scout_parser.add_argument("--source", choices=["trending", "new"], default="trending")

    memo_parser = subparsers.add_parser("memo", help="Detailed memo for a pool")
    memo_parser.add_argument("address", help="Pool address")

    log_parser = subparsers.add_parser("log", help="View decision log")
    log_parser.add_argument("--limit", type=int, default=10, help="Number of entries to show")

    args = parser.parse_args()

    print_banner()

    if args.command == "scout":
        cmd_scout(args)
    elif args.command == "memo":
        cmd_memo(args)
    elif args.command == "log":
        cmd_log(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()