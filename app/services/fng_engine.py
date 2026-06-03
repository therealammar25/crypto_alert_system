# ============================================================
# app/services/fng_engine.py
#
# Custom Fear & Greed Index — Price/Volume data se calculate
# ─────────────────────────────────────────────────────────────
#
# Industry standard (alternative.me) 5 factors use karta hai:
#   Volatility, Momentum/Volume, Social Media,
#   Bitcoin Dominance, Google Trends
#
# Hamare paas sirf price + volume hai, isliye 4 factors:
#
#   Factor 1 — Price Momentum     (35%) : avg weighted score of all coins
#   Factor 2 — BTC Signal         (25%) : BTC ki direction (market leader)
#   Factor 3 — Breadth            (25%) : % coins moving up vs down
#   Factor 4 — Stablecoin Flight  (15%) : high stable volume = fear
#
# Output: 0-100 score + label
#   0-20  : Extreme Fear  😱
#   21-40 : Fear          😨
#   41-59 : Neutral       😐
#   60-79 : Greed         😏
#   80-100: Extreme Greed 🤑
# ============================================================

from typing import List, Tuple, Dict
from app.models.db_models import Coin, AIResult
from app.utils.logger import get_logger

logger = get_logger("fng_engine")

# ── Weights ──────────────────────────────────────────────────
W_MOMENTUM   = 0.35
W_BTC        = 0.25
W_BREADTH    = 0.25
W_STABLE     = 0.15

# ── Known stablecoins (same list as ai_engine) ───────────────
STABLECOINS = {
    "usdt", "usdc", "usds", "usde", "dai", "busd",
    "tusd", "usdp", "gusd", "frax", "lusd", "usd1",
    "pyusd", "fdusd", "crvusd", "mkusd", "eurc",
    "eusd", "usdx", "susd", "musd", "husd"
}

# ── F&G Labels ───────────────────────────────────────────────
def _score_to_label(score: int) -> Tuple[str, str]:
    """Score se label + emoji nikalo"""
    if   score <= 20: return "Extreme Fear",  "😱"
    elif score <= 40: return "Fear",           "😨"
    elif score <= 59: return "Neutral",        "😐"
    elif score <= 79: return "Greed",          "😏"
    else:             return "Extreme Greed",  "🤑"


def compute_fng(
    coins: List[Coin],
    ai_results: List[AIResult]
) -> Dict:
    """
    Coin + AIResult list se Fear & Greed score compute karo.

    Returns dict:
        score       : int 0-100
        label       : str  e.g. "Fear"
        emoji       : str  e.g. "😨"
        display     : str  e.g. "Fear 😨"
        breakdown   : dict  har factor ka raw score
        interpretation : str  1-line summary
    """

    # ── Separate stables and non-stables ──
    pairs = list(zip(coins, ai_results))

    non_stable = [
        (c, r) for c, r in pairs
        if (c.symbol or "").lower() not in STABLECOINS
    ]
    stable_pairs = [
        (c, r) for c, r in pairs
        if (c.symbol or "").lower() in STABLECOINS
    ]

    if not non_stable:
        logger.warning("No non-stable coins for F&G calculation")
        return _default_fng()

    # ════════════════════════════════════════════════════════
    # FACTOR 1 — Price Momentum Score (35%)
    # Average blended score of all non-stable coins
    # vader_score is our -1..+1 final score from ai_engine
    # Convert to 0..100 range: (score + 1) / 2 * 100
    # ════════════════════════════════════════════════════════
    scores = [r.vader_score for _, r in non_stable if r.vader_score is not None]
    if scores:
        avg_raw = sum(scores) / len(scores)          # -1 to +1
        momentum_0_100 = (avg_raw + 1) / 2 * 100    # 0 to 100
    else:
        momentum_0_100 = 50.0

    # ════════════════════════════════════════════════════════
    # FACTOR 2 — BTC Signal (25%)
    # BTC is the market bellwether — its direction matters most
    # price_change_24h → sigmoid → 0..100
    # ════════════════════════════════════════════════════════
    btc_coin = next(
        (c for c, _ in non_stable if (c.symbol or "").upper() == "BTC"),
        None
    )
    if btc_coin:
        btc_change = btc_coin.price_change_24h or 0.0
        # Sigmoid: maps ±20% change to roughly 20..80 range
        import math
        btc_raw = 2.0 / (1.0 + math.exp(-0.12 * btc_change)) - 1.0  # -1..+1
        btc_0_100 = (btc_raw + 1) / 2 * 100
    else:
        btc_0_100 = 50.0  # no BTC data — neutral

    # ════════════════════════════════════════════════════════
    # FACTOR 3 — Market Breadth (25%)
    # % of coins going up vs going down
    # Pure bullish breadth → 100, pure bearish → 0
    # ════════════════════════════════════════════════════════
    up_coins   = sum(1 for c, _ in non_stable if (c.price_change_24h or 0) > 0.5)
    down_coins = sum(1 for c, _ in non_stable if (c.price_change_24h or 0) < -0.5)
    total_ns   = len(non_stable)

    if total_ns > 0:
        breadth_0_100 = (up_coins / total_ns) * 100
    else:
        breadth_0_100 = 50.0

    # ════════════════════════════════════════════════════════
    # FACTOR 4 — Stablecoin Flight (15%)
    # High stable volume relative to total = fear (people exiting)
    # High stable vol → low score (fear)
    # Low stable vol  → high score (greed / confidence)
    # ════════════════════════════════════════════════════════
    total_volume  = sum((c.total_volume or 0) for c, _ in pairs)
    stable_volume = sum((c.total_volume or 0) for c, _ in stable_pairs)

    if total_volume > 0:
        stable_ratio  = stable_volume / total_volume      # 0..1
        # High stable ratio = fear = low score
        # Typical stable ratio in normal market: 0.15-0.25
        # Normalize: ratio 0.0 → 100 (pure greed), 0.5+ → 0 (extreme fear)
        stable_0_100 = max(0, 100 - (stable_ratio / 0.5) * 100)
    else:
        stable_0_100 = 50.0

    # ════════════════════════════════════════════════════════
    # WEIGHTED FINAL SCORE
    # ════════════════════════════════════════════════════════
    final_raw = (
        momentum_0_100 * W_MOMENTUM +
        btc_0_100      * W_BTC      +
        breadth_0_100  * W_BREADTH  +
        stable_0_100   * W_STABLE
    )
    final_score = int(round(max(0, min(100, final_raw))))

    label, emoji = _score_to_label(final_score)
    display = f"{label} {emoji}"

    # ── Interpretation line ──
    interpretation = _make_interpretation(
        final_score, label, up_coins, down_coins, total_ns,
        btc_coin, stable_ratio if total_volume > 0 else 0
    )

    breakdown = {
        "momentum"  : round(momentum_0_100, 1),
        "btc_signal": round(btc_0_100, 1),
        "breadth"   : round(breadth_0_100, 1),
        "stable_flight": round(stable_0_100, 1),
    }

    logger.info(
        f"F&G Score: {final_score} → {display} | "
        f"Momentum={breakdown['momentum']:.0f} "
        f"BTC={breakdown['btc_signal']:.0f} "
        f"Breadth={breakdown['breadth']:.0f} "
        f"Stable={breakdown['stable_flight']:.0f}"
    )

    return {
        "score"         : final_score,
        "label"         : label,
        "emoji"         : emoji,
        "display"       : display,
        "breakdown"     : breakdown,
        "interpretation": interpretation,
        "coins_up"      : up_coins,
        "coins_down"    : down_coins,
        "coins_neutral" : total_ns - up_coins - down_coins,
        "total_coins"   : total_ns,
    }


def _make_interpretation(
    score: int,
    label: str,
    up: int,
    down: int,
    total: int,
    btc_coin,
    stable_ratio: float
) -> str:
    """Score se context-aware 1-line interpretation banao"""

    btc_part = ""
    if btc_coin:
        ch = btc_coin.price_change_24h or 0
        btc_part = f" BTC {ch:+.1f}%."

    breadth_part = f"{up}/{total} coins up" if total > 0 else ""

    if   score <= 20:
        return f"Market heavily risk-off — {breadth_part}, investors fleeing to safety.{btc_part}"
    elif score <= 40:
        return f"Cautious sentiment — {breadth_part}, selling pressure dominant.{btc_part}"
    elif score <= 59:
        return f"Mixed signals — {breadth_part}, no clear directional conviction.{btc_part}"
    elif score <= 79:
        return f"Risk appetite building — {breadth_part}, buyers in control.{btc_part}"
    else:
        return f"Strong FOMO active — {breadth_part}, euphoric buying across board.{btc_part}"


def _default_fng() -> Dict:
    return {
        "score"         : 50,
        "label"         : "Neutral",
        "emoji"         : "😐",
        "display"       : "Neutral 😐",
        "breakdown"     : {"momentum": 50, "btc_signal": 50, "breadth": 50, "stable_flight": 50},
        "interpretation": "Insufficient data for F&G calculation.",
        "coins_up"      : 0,
        "coins_down"    : 0,
        "coins_neutral" : 0,
        "total_coins"   : 0,
    }