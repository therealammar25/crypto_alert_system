# ============================================================
# app/services/ai_engine.py
#
# SCORING ENGINE — Pure Price Momentum
# ─────────────────────────────────────────────────────────────
# CoinGecko se jo data aata hai (price_change, volume,
# market_cap) usse 3 factors mein score karo:
#
#   Factor 1 — Price Momentum   (50%) : 24h price change
#   Factor 2 — Volume Surge     (30%) : volume/market_cap ratio
#   Factor 3 — Volatility Guard (20%) : extreme moves penalize
#
# Stablecoins HARDCODE neutral nahi hain — agar USDT/USDC
# depeg ho jaye (+/-2% threshold cross kare) to woh bhi
# proper Bearish/Bullish signal lenge jaise koi bhi coin.
#
# VADER + BERT structure rakha hai — jab news/social API
# add karo to sirf _get_text() update karna hoga, baaki same.
# Abhi text-based score = 0.0 (disabled) kyunki hamare paas
# real news text nahi, sirf price data hai.
# ============================================================

import math
from typing import List, Tuple, Dict
from sqlalchemy.orm import Session
from app.models.db_models import Coin, AIResult
from app.utils.logger import ai_logger

# ── Weights ──────────────────────────────────────────────────
W_PRICE      = 0.50   # price momentum
W_VOLUME     = 0.30   # volume surge
W_VOLATILITY = 0.20   # volatility guard

# ── Signal thresholds ─────────────────────────────────────────
# Lowered from ±0.30 to ±0.18 so moderate price moves
# (e.g. -5% BNB, +3% TON) get proper BUY/SELL signals
# instead of always falling into the HOLD dead zone.
BULLISH_THRESHOLD =  0.18
BEARISH_THRESHOLD = -0.18

# ── Stablecoin depeg threshold ────────────────────────────────
# Stablecoin normally +/-0.1% mein rehta hai
# Agar yeh cross ho to depeg event — strong signal dena hai
STABLECOIN_DEPEG_THRESHOLD = 2.0   # %

# Stablecoins list — sirf log/depeg-detection ke liye
KNOWN_STABLECOINS = {
    "usdt", "usdc", "usds", "usde", "dai", "busd",
    "tusd", "usdp", "gusd", "frax", "lusd", "usd1",
    "pyusd", "fdusd", "crvusd", "mkusd", "eurc",
    "eusd", "usdx", "susd", "musd", "husd"
}


class AIEngine:
    """
    Price Momentum Scoring Engine.

    Score -1.0 se +1.0 ke beech hota hai:
      >= +0.35  ->  Bullish  BUY
      <= -0.35  ->  Bearish  SELL
      baqi      ->  Neutral  HOLD
    """

    def __init__(self):
        ai_logger.info("AIEngine (Price Momentum) initialized")
        ai_logger.info(
            f"   Weights: Price={W_PRICE} "
            f"Volume={W_VOLUME} "
            f"Volatility={W_VOLATILITY}"
        )

    # ════════════════════════════════════════════════════════
    # FACTOR 1 — Price Momentum Score
    # ════════════════════════════════════════════════════════
    def _price_momentum_score(self, price_change: float) -> float:
        """
        24h price change % ko -1.0 ... +1.0 mein convert karo.

        Sigmoid function use karo taaki:
          - Small moves  (+/-2%)  -> small score  (+/-0.20)
          - Medium moves (+/-10%) -> medium score (+/-0.60)
          - Large moves  (+/-20%) -> strong score (+/-0.85)
          - Extreme      (+/-50%) -> nearly +/-1.0

        Formula: 2 / (1 + e^(-k*x)) - 1
        k=0.15 gives good spread for crypto volatility
        """
        if price_change == 0:
            return 0.0
        k = 0.15
        score = 2.0 / (1.0 + math.exp(-k * price_change)) - 1.0
        return round(score, 4)

    # ════════════════════════════════════════════════════════
    # FACTOR 2 — Volume Surge Score
    # ════════════════════════════════════════════════════════
    def _volume_surge_score(
        self,
        volume: float,
        market_cap: float,
        price_change: float
    ) -> float:
        """
        Volume/MarketCap ratio se score nikalo.

        vol_ratio categories:
          > 0.30  -> extremely high volume  (strong confirmation)
          > 0.15  -> high volume            (good confirmation)
          > 0.05  -> normal volume          (weak confirmation)
          <= 0.05 -> low volume             (signal unreliable)

        Volume score is DIRECTIONAL:
          price up   + high volume = positive boost
          price down + high volume = negative boost (confirms drop)
          price up   + low volume  = signal weaker
        """
        if market_cap <= 0 or volume <= 0:
            return 0.0

        vol_ratio = volume / market_cap

        if   vol_ratio > 0.30: vol_strength = 1.0
        elif vol_ratio > 0.15: vol_strength = 0.7
        elif vol_ratio > 0.05: vol_strength = 0.4
        else:                  vol_strength = 0.25  # was 0.1 — caused too many HOLDs

        direction = 1.0 if price_change >= 0 else -1.0
        score = direction * vol_strength
        return round(score, 4)

    # ════════════════════════════════════════════════════════
    # FACTOR 3 — Volatility Guard Score
    # ════════════════════════════════════════════════════════
    def _volatility_guard_score(self, price_change: float) -> float:
        """
        Extreme price moves pe confidence penalize karo.

        Agar coin +40% ya -40% hua hai to pump/dump/manipulation
        ho sakta hai — score ko neutral ki taraf pull karo.

          |change| < 15%  -> no penalty     (+0.10 boost)
          |change| < 30%  -> small penalty  (0.00)
          |change| >= 30% -> penalty        (-0.20)
        """
        abs_change = abs(price_change)

        if   abs_change < 15: return  0.10
        elif abs_change < 30: return  0.00
        else:                 return -0.20

    # ════════════════════════════════════════════════════════
    # FINAL WEIGHTED SCORE
    # ════════════════════════════════════════════════════════
    def _compute_final_score(
        self,
        price_change: float,
        volume: float,
        market_cap: float
    ) -> Tuple[float, str, Dict]:
        """
        3 factors combine karke final score nikalo.

        Returns:
            final_score  : -1.0 to +1.0
            signal_label : Bullish / Neutral / Bearish
            breakdown    : har factor ka score (debug/log ke liye)
        """
        p_score = self._price_momentum_score(price_change)
        v_score = self._volume_surge_score(volume, market_cap, price_change)
        g_score = self._volatility_guard_score(price_change)

        final = round(
            (p_score * W_PRICE) +
            (v_score * W_VOLUME) +
            (g_score * W_VOLATILITY),
            4
        )

        # Clamp to -1.0 ... +1.0
        final = max(-1.0, min(1.0, final))

        if   final >= BULLISH_THRESHOLD: label = "Bullish"
        elif final <= BEARISH_THRESHOLD: label = "Bearish"
        else:                            label = "Neutral"

        breakdown = {
            "price_score"     : p_score,
            "volume_score"    : v_score,
            "volatility_guard": g_score,
            "final"           : final
        }

        return final, label, breakdown

    # ════════════════════════════════════════════════════════
    # ANALYZE SINGLE COIN
    # ════════════════════════════════════════════════════════
    def analyze_coin(self, coin: Coin, db: Session) -> AIResult:

        price_change = coin.price_change_24h or 0.0
        volume       = coin.total_volume     or 0.0
        market_cap   = coin.market_cap       or 0.0
        symbol_lower = (coin.symbol or "").lower()

        is_stable = symbol_lower in KNOWN_STABLECOINS

        # ── Score compute karo ──
        final_score, signal_label, breakdown = self._compute_final_score(
            price_change, volume, market_cap
        )

        # ── Stablecoin depeg detection ──
        if is_stable and abs(price_change) >= STABLECOIN_DEPEG_THRESHOLD:
            ai_logger.warning(
                f"DEPEG DETECTED: {coin.name} ({coin.symbol}) "
                f"moved {price_change:+.2f}% — treating as real signal"
            )

        # ── Signal emoji ──
        if   signal_label == "Bullish": signal = "BUY"
        elif signal_label == "Bearish": signal = "SELL"
        else:                           signal = "HOLD"

        # ── Log ──
        stable_tag = " [STABLE]" if is_stable else ""
        ai_logger.info(
            f"{coin.name:<22}{stable_tag} | "
            f"24h: {price_change:+6.2f}% | "
            f"P={breakdown['price_score']:+.3f} "
            f"V={breakdown['volume_score']:+.3f} "
            f"G={breakdown['volatility_guard']:+.3f} | "
            f"Score: {final_score:+.4f} -> {signal}"
        )

        # ── DB mapping ──
        # vader_label = price direction alone  (Factor 1 result)
        # bert_label  = final signal           (all 3 factors)
        # vader_score = final blended score    (-1 to +1)
        # bert_score  = volume strength        (0 to 1)
        # agreement   = True jab price + volume same direction mein hon

        price_direction = "Bullish" if price_change >  0.5 else \
                          "Bearish" if price_change < -0.5 else "Neutral"
        vol_direction   = "Bullish" if breakdown['volume_score'] >  0.1 else \
                          "Bearish" if breakdown['volume_score'] < -0.1 else "Neutral"
        agreement = (price_direction == vol_direction)

        # ── Dynamic confidence score ──
        # Combines:
        #   - Final score strength
        #   - Actual market move magnitude
        #
        # Result:
        #   weak move  -> low confidence
        #   strong move + strong score -> high confidence

        confidence_score = min(
            1.0,
            round(
                abs(final_score) +
                (abs(price_change) / 25.0),
                4
            )
        )  

        existing = db.query(AIResult).filter(
            AIResult.coin_id == coin.id
        ).first()

        if existing:
            existing.vader_label = price_direction
            existing.vader_score = final_score
            existing.bert_label  = signal_label
            existing.bert_score  = confidence_score
            existing.agreement   = agreement
            db.commit()
            db.refresh(existing)
            return existing
        else:
            result = AIResult(
                coin_id     = coin.id,
                vader_label = price_direction,
                vader_score = final_score,
                bert_label  = signal_label,
                bert_score  = confidence_score,
                agreement   = agreement
            )
            db.add(result)
            db.commit()
            db.refresh(result)
            return result

    # ════════════════════════════════════════════════════════
    # ANALYZE ALL COINS
    # ════════════════════════════════════════════════════════
    def analyze_all_coins(
        self,
        coins: List[Coin],
        db: Session
    ) -> Tuple[List[AIResult], Dict]:

        ai_logger.info("=" * 60)
        ai_logger.info(f"Scoring {len(coins)} coins — Price Momentum Engine")
        ai_logger.info(
            f"   Weights -> Price: {int(W_PRICE*100)}%  "
            f"Volume: {int(W_VOLUME*100)}%  "
            f"Volatility Guard: {int(W_VOLATILITY*100)}%"
        )
        ai_logger.info("=" * 60)

        results = []
        stats = {
            'total'     : len(coins),
            'bullish'   : 0,
            'neutral'   : 0,
            'bearish'   : 0,
            'stablecoin': 0,
            'depeg'     : 0,
            'agreement' : 0,
            'errors'    : 0
        }

        for coin in coins:
            try:
                result = self.analyze_coin(coin, db)
                results.append(result)

                sym = (coin.symbol or "").lower()
                if sym in KNOWN_STABLECOINS:
                    stats['stablecoin'] += 1
                    if abs(coin.price_change_24h or 0) >= STABLECOIN_DEPEG_THRESHOLD:
                        stats['depeg'] += 1

                if   result.bert_label == "Bullish": stats['bullish']  += 1
                elif result.bert_label == "Neutral": stats['neutral']  += 1
                elif result.bert_label == "Bearish": stats['bearish']  += 1

                if result.agreement:
                    stats['agreement'] += 1

            except Exception as e:
                stats['errors'] += 1
                ai_logger.error(f"ERROR {coin.name}: {e}")
                continue

        ai_logger.info("=" * 60)
        ai_logger.info("SCORING COMPLETE!")
        ai_logger.info(f"   Bullish    : {stats['bullish']}")
        ai_logger.info(f"   Neutral    : {stats['neutral']}")
        ai_logger.info(f"   Bearish    : {stats['bearish']}")
        ai_logger.info(
            f"   Stablecoin : {stats['stablecoin']} "
            f"({stats['depeg']} depeg events)"
        )
        ai_logger.info(f"   P+V Agree  : {stats['agreement']}/{stats['total']}")
        if stats['errors']:
            ai_logger.error(f"   Errors     : {stats['errors']}")
        ai_logger.info("=" * 60)

        return results, stats