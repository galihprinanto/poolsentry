"""Pure scoring engine for PoolSentry — no I/O, just math and rules."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from .config import CONFIG

@dataclass
class ScoreResult:
    """The result of a scoring evaluation."""
    score: int  # 0-100 (high is risky)
    verdict: str  # GO, CAUTION, BLOCK
    flags: List[str] = field(default_factory=list)
    breakdown: Dict[str, Any] = field(default_factory=dict)
    reasons: List[str] = field(default_factory=list)


def extract_base_token(token_info):
    """Return base-token attributes from a pool token-info payload.

    Live CoinGecko Onchain shape: {"data": [{"attributes": {...}}, ...]}
    (base token first, quote token second). Legacy/demo shape:
    {"data": {"attributes": {"base_token": {...}}}}. Returns {} when the
    payload carries no token info — callers must label that honestly.
    """
    if not isinstance(token_info, dict):
        return {}
    data = token_info.get("data")
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and isinstance(item.get("attributes"), dict):
                return item["attributes"]
        return {}
    if isinstance(data, dict):
        attrs = data.get("attributes")
        if isinstance(attrs, dict):
            bt = attrs.get("base_token")
            if isinstance(bt, dict):
                return bt
            return attrs
    return {}


def holders_top10_pct(base_token):
    """Top-10 holder % from either payload shape, or None if not provided."""
    holders = base_token.get("holders") if isinstance(base_token, dict) else None
    if not isinstance(holders, dict):
        return None
    val = holders.get("top_10_pct")
    if val is None:
        dist = holders.get("distribution_percentage")
        if isinstance(dist, dict):
            val = dist.get("top_10")
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None

class ScoringEngine:
    """Evaluates pool metrics against risk rules."""

    def __init__(self, config=None):
        self.config = config or CONFIG

    def evaluate(self, pool_data: Dict[str, Any], token_info: Optional[Dict[str, Any]] = None) -> ScoreResult:
        """
        Evaluate a pool based on its attributes and token security info.
        Higher score = Higher risk.
        """
        attr = pool_data.get("attributes", {})
        reasons = []
        flags = []
        breakdown = {}
        
        # 1. HARD RED FLAGS (Direct BLOCK)
        hard_block = False
        
        # Mint/Freeze Authority
        base_token = extract_base_token(token_info)
        
        mint_auth = base_token.get("mint_authority")
        freeze_auth = base_token.get("freeze_authority")
        
        if mint_auth and mint_auth.lower() != "no":
            flags.append("RED_FLAG_MINT_AUTHORITY")
            reasons.append(f"Mint authority is ACTIVE ({mint_auth})")
            hard_block = True
            
        if freeze_auth and freeze_auth.lower() != "no":
            flags.append("RED_FLAG_FREEZE_AUTHORITY")
            reasons.append(f"Freeze authority is ACTIVE ({freeze_auth})")
            hard_block = True

        # Liquidity check
        liquidity = float(attr.get("volume_usd", 0)) # Fallback if reserves not found, but client should handle normalization
        # In CG Onchain API, reserves might be in relationships or specific fields.
        # For now we use volume_usd as a proxy or assume client normalized 'liquidity_usd'
        liquidity_usd = float(attr.get("liquidity_usd", 0)) or float(attr.get("reserve_in_usd", 0))
        
        if liquidity_usd < 500 and liquidity_usd > 0:
            flags.append("RED_FLAG_LOW_LIQUIDITY")
            reasons.append(f"Extremely low liquidity: ${liquidity_usd:.2f}")
            hard_block = True

        # Holder concentration (if available)
        top_10_pct = holders_top10_pct(base_token)
        if top_10_pct is not None:
            if top_10_pct > self.config.holder_conc_red_pct:
                flags.append("RED_FLAG_HOLDER_CONCENTRATION")
                reasons.append(f"Extremely high holder concentration: Top 10 hold {top_10_pct:.1f}%")
                hard_block = True

        # 2. WEIGHTED SCORING
        risk_score = 0
        
        # A. Liquidity (Weight 25)
        liq_score = 0
        if liquidity_usd < self.config.liquidity_yellow_usd:
            liq_score = 100
        elif liquidity_usd < self.config.liquidity_green_usd:
            liq_score = 50
        breakdown["liquidity"] = {"value": liquidity_usd, "score": liq_score}
        risk_score += (liq_score * self.config.w_liquidity) / 100

        # B. Pool Age (Weight 15)
        age_score = 0
        created_at_str = attr.get("pool_created_at")
        age_hours = 0
        if created_at_str:
            try:
                # Handle ISO 8601
                created_at = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))
                now = datetime.now(timezone.utc)
                age_hours = (now - created_at).total_seconds() / 3600
                
                if age_hours < self.config.pool_age_yellow_hours:
                    age_score = 100
                elif age_hours < self.config.pool_age_green_hours:
                    age_score = 50
            except Exception:
                age_score = 50 # Unknown age is risky
        breakdown["pool_age"] = {"value": age_hours, "score": age_score}
        risk_score += (age_score * self.config.w_pool_age) / 100

        # C. Volume to Liquidity (Weight 15)
        vol_score = 0
        volume_24h = float(attr.get("volume_usd", 0))
        v_l_ratio = (volume_24h / liquidity_usd * 100) if liquidity_usd > 0 else 100
        if v_l_ratio > self.config.volume_to_liq_red:
            vol_score = 100
        elif v_l_ratio > self.config.volume_to_liq_yellow:
            vol_score = 50
        breakdown["vol_to_liq"] = {"value": v_l_ratio, "score": vol_score}
        risk_score += (vol_score * self.config.w_vol_to_liq) / 100

        # D. Volatility (Weight 10)
        pcp = attr.get("price_change_percentage", {})
        if isinstance(pcp, dict):
            price_change = abs(float(pcp.get("h24", 0)))
        else:
            price_change = abs(float(pcp))
            
        volat_score = 0
        if price_change > self.config.price_change_red_pct:
            volat_score = 100
        elif price_change > self.config.price_change_yellow_pct:
            volat_score = 50
        breakdown["volatility"] = {"value": price_change, "score": volat_score}
        risk_score += (volat_score * self.config.w_volatility) / 100

        # E. FDV vs Market Cap (Weight 10)
        fdv = float(attr.get("fdv_usd") or 0)
        mc = float(attr.get("market_cap_usd") or 0)
        ratio = (fdv / mc) if mc > 0 else 10.0 # High default risk if MC is unknown
        ratio_score = 0
        if ratio > self.config.fdv_mc_ratio_red:
            ratio_score = 100
        elif ratio > self.config.fdv_mc_ratio_yellow:
            ratio_score = 50
        breakdown["fdv_mc"] = {"value": ratio, "score": ratio_score}
        risk_score += (ratio_score * self.config.w_fdv_mc) / 100

        # F. Buy/Sell Imbalance (Weight 10)
        tx = attr.get("transactions", {}).get("h24", {})
        buys = tx.get("buys", 0)
        sells = tx.get("sells", 0)
        total_tx = buys + sells
        bs_score = 0
        if total_tx > 0:
            buy_ratio = buys / total_tx
            if buy_ratio < 0.2 or buy_ratio > 0.8:
                bs_score = 100
            elif buy_ratio < 0.4 or buy_ratio > 0.6:
                bs_score = 50
        breakdown["buy_sell"] = {"buys": buys, "sells": sells, "score": bs_score}
        risk_score += (bs_score * self.config.w_buy_sell) / 100

        # G. GT Score (Weight 10)
        gt_score_val = base_token.get("gt_score")
        gt_score_norm = 0
        if gt_score_val is not None:
            if gt_score_val < self.config.gt_score_red:
                gt_score_norm = 100
            elif gt_score_val < self.config.gt_score_yellow:
                gt_score_norm = 50
        else:
            gt_score_norm = 50 # Default middle risk if unknown
        breakdown["gt_score"] = {"value": gt_score_val, "score": gt_score_norm}
        risk_score += (gt_score_norm * self.config.w_gt_score) / 100

        # H. Metadata (Weight 5)
        socials = base_token.get("socials") or {}
        has_twitter = bool(socials.get("twitter") or base_token.get("twitter_handle"))
        has_website = bool(socials.get("website") or base_token.get("websites"))
        meta_score = 0
        if not (has_twitter or has_website):
            meta_score = 100
        elif not (has_twitter and has_website):
            meta_score = 50
        breakdown["metadata"] = {"twitter": has_twitter, "website": has_website, "score": meta_score}
        risk_score += (meta_score * self.config.w_metadata) / 100

        # Final Result
        final_score = int(risk_score)
        
        if hard_block or final_score >= self.config.verdict_caution_max:
            verdict = "BLOCK"
        elif final_score >= self.config.verdict_go_max:
            verdict = "CAUTION"
        else:
            verdict = "GO"

        # Final sanity check for reason collection
        if liq_score >= 50:
            reasons.append(f"Low liquidity: ${liquidity_usd:,.2f}")
        if age_score >= 100:
            reasons.append("New pool: less than 1 hour old")
        if bs_score >= 100:
            reasons.append("Significant buy/sell imbalance")

        return ScoreResult(
            score=final_score,
            verdict=verdict,
            flags=flags,
            breakdown=breakdown,
            reasons=reasons
        )
