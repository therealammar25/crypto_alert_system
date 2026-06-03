# ============================================================
# app/services/notifier.py
#
# 5 Alert Types — Direct score + price_change based
# ─────────────────────────────────────────────────────────────
#
#  STRONG_BULLISH : final_score >= +0.50  (strong surge confirmed)
#  PRICE_SURGE    : price_change >= +10%  (raw surge)
#  STRONG_BEARISH : final_score <= -0.50  (strong drop confirmed)
#  BEARISH        : final_score <= -0.35  (moderate drop confirmed)
#  PRICE_DROP     : price_change <= -5%   (raw drop)
#
# REMOVED: MODERATE_BEARISH (vader_label == "Bearish" check)
#   — vader_label ab price direction hai (>+0.5% = Bullish,
#     <-0.5% = Bearish) isliye har small drop pe alert aa raha tha
#   — Score-based check se sirf real signals aayenge
# ============================================================

from datetime import datetime
from typing import List, Dict, Tuple
from sqlalchemy.orm import Session
from app.models.db_models import Coin, AIResult, Alert
from app.utils.logger import alert_logger

# ── Thresholds ────────────────────────────────────────────────
# Aligned with ai_engine.py new thresholds (±0.18 BUY/SELL)
# STRONG signals still require ±0.40 (high confidence only)
# BEARISH moderate lowered from -0.35 to -0.25
STRONG_BULLISH_SCORE  =  0.40   # was 0.50
STRONG_BEARISH_SCORE  = -0.40   # was -0.50
BEARISH_SCORE         = -0.25   # was -0.35
PRICE_DROP_THRESHOLD  = -5.0    # %
PRICE_SURGE_THRESHOLD = 10.0    # %

STABLECOINS = {
    "usdt", "usdc", "usds", "usde", "dai", "busd",
    "tusd", "usdp", "gusd", "frax", "lusd", "usd1",
    "pyusd", "fdusd", "crvusd", "mkusd", "eurc",
    "eusd", "usdx", "susd", "musd", "husd"
}


class Notifier:

    def _check_coin(self, coin: Coin, result: AIResult) -> List[Dict]:
        alerts    = []
        score     = result.vader_score       # final blended score (-1 to +1)
        change    = coin.price_change_24h or 0.0
        is_stable = (coin.symbol or "").lower() in STABLECOINS

        # Stablecoin: sirf depeg pe alert (>= 2% move)
        if is_stable and abs(change) < 2.0:
            return []

        # ── STRONG_BULLISH ──
        if score >= STRONG_BULLISH_SCORE:
            alerts.append({
                'alert_type': "STRONG_BULLISH",
                'reason'    : f"Strong bullish momentum confirmed — score {score:+.3f}, price {change:+.2f}%",
                'confidence': "HIGH",
                'action'    : "BUY — strong bullish signal with volume confirmation"
            })

        # ── PRICE_SURGE (sirf agar STRONG_BULLISH nahi tha) ──
        if change >= PRICE_SURGE_THRESHOLD and not is_stable:
            if not any(a['alert_type'] == "STRONG_BULLISH" for a in alerts):
                alerts.append({
                    'alert_type': "PRICE_SURGE",
                    'reason'    : f"Price surged {change:+.2f}% in 24h (score: {score:+.3f})",
                    'confidence': "HIGH" if change >= 20 else "MEDIUM",
                    'action'    : "STRONG OPPORTUNITY" if change >= 20 else "OPPORTUNITY — significant price surge detected"
                })

        # ── STRONG_BEARISH ──
        if score <= STRONG_BEARISH_SCORE:
            alerts.append({
                'alert_type': "STRONG_BEARISH",
                'reason'    : f"Strong bearish momentum confirmed — score {score:+.3f}, price {change:+.2f}%",
                'confidence': "HIGH",
                'action'    : "SELL — strong bearish signal with volume confirmation"
            })

        # ── BEARISH (moderate, sirf agar STRONG_BEARISH nahi tha) ──
        elif score <= BEARISH_SCORE:
            alerts.append({
                'alert_type': "BEARISH",
                'reason'    : f"Bearish momentum detected — score {score:+.3f}, price {change:+.2f}%",
                'confidence': "MEDIUM",
                'action'    : "CAUTION — bearish signal, monitor closely"
            })

        # ── PRICE_DROP (sirf agar STRONG_BEARISH nahi tha) ──
        if change <= PRICE_DROP_THRESHOLD and not is_stable:
            if not any(a['alert_type'] == "STRONG_BEARISH" for a in alerts):
                alerts.append({
                    'alert_type': "PRICE_DROP",
                    'reason'    : f"Price dropped {change:+.2f}% in 24h (score: {score:+.3f})",
                    'confidence': "HIGH" if change <= -10 else "MEDIUM",
                    'action'    : "URGENT SELL" if change <= -10 else "CAUTION — notable price decline"
                })

        return alerts

    def _save_alert(self, coin, result, alert_data, db) -> Alert:
        alert = Alert(
            coin_id     = coin.id,
            alert_type  = alert_data['alert_type'],
            reason      = alert_data['reason'],
            vader_score = result.vader_score,
            bert_score  = result.bert_score,
            price       = coin.current_price,
            price_change= coin.price_change_24h,
            confidence  = alert_data['confidence'],
            action      = alert_data['action'],
            is_sent     = False
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return alert

    def _print_alert(self, coin, result, alert_data):
        emoji_map = {
            "STRONG_BULLISH": "🟢",
            "PRICE_SURGE"   : "📈",
            "STRONG_BEARISH": "🔴",
            "BEARISH"       : "🟠",
            "PRICE_DROP"    : "📉"
        }
        emoji = emoji_map.get(alert_data['alert_type'], "⚠️")
        alert_logger.warning(
            f"\n{'='*55}\n"
            f"{emoji} ALERT: {coin.name} ({coin.symbol})\n"
            f"   Type       : {alert_data['alert_type']}\n"
            f"   Reason     : {alert_data['reason']}\n"
            f"   Price      : ${coin.current_price:,.4f}\n"
            f"   24h Change : {coin.price_change_24h:+.2f}%\n"
            f"   Score      : {result.vader_score:+.4f}\n"
            f"   Confidence : {alert_data['confidence']}\n"
            f"   Action     : {alert_data['action']}\n"
            f"   Time       : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"{'='*55}"
        )

    def process_alerts(self, coins, results, db) -> Tuple[List[Alert], Dict]:
        alert_logger.info("=" * 50)
        alert_logger.info("🚨 Running Alert System...")
        alert_logger.info(f"   SURGE  >= +{PRICE_SURGE_THRESHOLD}%  |  DROP  <= {PRICE_DROP_THRESHOLD}%")
        alert_logger.info(f"   STRONG_BULLISH score >= {STRONG_BULLISH_SCORE}")
        alert_logger.info(f"   STRONG_BEARISH score <= {STRONG_BEARISH_SCORE}")
        alert_logger.info(f"   BEARISH        score <= {BEARISH_SCORE}")
        alert_logger.info("=" * 50)

        all_alerts = []
        stats = {
            'total_checked' : len(coins),
            'strong_bullish': 0,
            'price_surge'   : 0,
            'strong_bearish': 0,
            'bearish'       : 0,
            'price_drop'    : 0,
            'skipped_stable': 0,
            'total_alerts'  : 0
        }

        for coin, result in zip(coins, results):
            try:
                alert_list = self._check_coin(coin, result)

                # Stablecoin skip count
                if not alert_list and (coin.symbol or "").lower() in STABLECOINS:
                    stats['skipped_stable'] += 1
                    continue

                for alert_data in alert_list:
                    saved = self._save_alert(coin, result, alert_data, db)
                    all_alerts.append(saved)
                    self._print_alert(coin, result, alert_data)

                    t = alert_data['alert_type']
                    if   t == "STRONG_BULLISH": stats['strong_bullish'] += 1
                    elif t == "PRICE_SURGE"   : stats['price_surge']    += 1
                    elif t == "STRONG_BEARISH": stats['strong_bearish'] += 1
                    elif t == "BEARISH"        : stats['bearish']        += 1
                    elif t == "PRICE_DROP"     : stats['price_drop']     += 1
                    stats['total_alerts'] += 1

            except Exception as e:
                alert_logger.error(f"❌ Alert error for {coin.name}: {e}")
                continue

        alert_logger.info("=" * 50)
        alert_logger.info("✅ ALERT SYSTEM COMPLETE!")
        alert_logger.info(f"   Coins checked    : {stats['total_checked']}")
        alert_logger.info(f"   Stables skipped  : {stats['skipped_stable']}")
        alert_logger.info(f"   Total alerts     : {stats['total_alerts']}")
        alert_logger.info(f"   🟢 Strong Bullish: {stats['strong_bullish']}")
        alert_logger.info(f"   📈 Price Surge   : {stats['price_surge']}")
        alert_logger.info(f"   🔴 Strong Bearish: {stats['strong_bearish']}")
        alert_logger.info(f"   🟠 Bearish       : {stats['bearish']}")
        alert_logger.info(f"   📉 Price Drop    : {stats['price_drop']}")
        alert_logger.info("=" * 50)

        return all_alerts, stats