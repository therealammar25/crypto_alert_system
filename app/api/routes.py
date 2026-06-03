# ============================================================
# app/api/routes.py
# ============================================================

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import Optional

from app.services.ai_engine import KNOWN_STABLECOINS, AIEngine
from app.services.fng_engine import compute_fng
from app.models.db_models import get_db, Coin, AIResult, Alert, ProcessingLog, CoinHistory
import requests as req
from app.utils.logger import api_logger
from app.utils.config import settings

router = APIRouter()


# ══════════════════════════════════════════════════════
# ROUTE 1: GET /market-snapshot
# ══════════════════════════════════════════════════════
@router.get("/market-snapshot")
def get_market_snapshot(
    sentiment: Optional[str] = None,
    search: Optional[str]    = None,
    db: Session = Depends(get_db)
):
    try:
        # Latest coin per coin_id — max(id) use karo, timestamp nahi
        # Timestamp approach microsecond mismatch deti thi
        subq = (
            db.query(func.max(Coin.id).label("max_id"))
            .group_by(Coin.coin_id)
            .subquery()
        )

        query = (
            db.query(Coin, AIResult)
            .filter(Coin.id.in_(subq))
            .join(AIResult, Coin.id == AIResult.coin_id)
            .order_by(desc(Coin.market_cap))
        )

        if sentiment:
            query = query.filter(AIResult.bert_label == sentiment.capitalize())
        if search:
            query = query.filter(
                (Coin.name.ilike(f"%{search}%")) |
                (Coin.symbol.ilike(f"%{search}%"))
            )

        total_fetch = settings.COINS_PER_PAGE * settings.TOTAL_PAGES
        latest = query.limit(total_fetch).all()

        # ── Fear & Greed Index ──
        all_coins   = [coin for coin, _ in latest]
        all_results = [ai   for _, ai  in latest]
        fng = compute_fng(all_coins, all_results)

        last_run = db.query(ProcessingLog).order_by(
            desc(ProcessingLog.started_at)
        ).first()

        return {
            "status"              : "success",
            "fetched_coins"       : len(latest),
            "last_updated"        : str(last_run.completed_at) if last_run else "Never",
            "next_update_minutes" : settings.FETCH_INTERVAL_MINUTES,
            "fear_and_greed": {
                "score"         : fng["score"],
                "label"         : fng["label"],
                "emoji"         : fng["emoji"],
                "display"       : fng["display"],
                "interpretation": fng["interpretation"],
                "coins_up"      : fng["coins_up"],
                "coins_down"    : fng["coins_down"],
                "coins_neutral" : fng["coins_neutral"],
                "total_coins"   : fng["total_coins"],
                "breakdown"     : fng["breakdown"],
                "note"          : "Stablecoins excluded. Factors: Price Momentum 35%, BTC Signal 25%, Breadth 25%, Stablecoin Flight 15%"
            },
            "coins": [
                {
                    "rank"      : i + 1,
                    "name"      : coin.name,
                    "symbol"    : coin.symbol,
                    "price"     : coin.current_price,
                    "change_24h": f"{coin.price_change_24h:+.2f}%",
                    "market_cap": coin.market_cap,
                    "is_stable" : (coin.symbol or "").lower() in KNOWN_STABLECOINS,
                    "sentiment" : ai.bert_label,
                    "score"     : ai.vader_score,
                    "confidence": ai.bert_score,
                    "signal"    : "🟢 BUY"  if ai.bert_label == "Bullish"
                                  else "🔴 SELL" if ai.bert_label == "Bearish"
                                  else "⚪ HOLD"
                }
                for i, (coin, ai) in enumerate(latest)
            ]
        }

    except Exception as e:
        api_logger.error(f"❌ /market-snapshot: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ══════════════════════════════════════════════════════
# ROUTE 2: GET /alerts
# ══════════════════════════════════════════════════════
@router.get("/alerts")
def get_alerts(
    limit: int            = 50,
    latest_run_only: bool = False,
    db: Session = Depends(get_db)
):
    try:
        query = db.query(Alert, Coin).join(Coin, Alert.coin_id == Coin.id)

        if latest_run_only:
            last_run = db.query(ProcessingLog).order_by(
                desc(ProcessingLog.started_at)
            ).first()
            if last_run and last_run.started_at:
                query = query.filter(Alert.created_at >= last_run.started_at)

        alerts = query.order_by(desc(Alert.created_at)).limit(limit).all()

        def get_signal(alert_type: str) -> str:
            if alert_type in ("STRONG_BEARISH", "BEARISH"):  return "🔴 SELL"
            if alert_type == "STRONG_BULLISH":                return "🟢 BUY"
            if alert_type == "PRICE_SURGE":                   return "📈 SURGE"
            if alert_type == "PRICE_DROP":                    return "📉 DROP"
            return "⚠️ WATCH"

        return {
            "status"         : "success",
            "count"          : len(alerts),
            "latest_run_only": latest_run_only,
            "alerts": [
                {
                    "id"         : alert.id,
                    "coin"       : coin.name,
                    "symbol"     : coin.symbol,
                    "alert_type" : alert.alert_type,
                    "reason"     : alert.reason,
                    "confidence" : alert.confidence,
                    "action"     : alert.action,
                    "price"      : alert.price,
                    "price_change": f"{alert.price_change:+.2f}%" if alert.price_change else "N/A",
                    "score"      : alert.vader_score,
                    "signal"     : get_signal(alert.alert_type),
                    "created_at" : str(alert.created_at)
                }
                for alert, coin in alerts
            ]
        }

    except Exception as e:
        api_logger.error(f"❌ /alerts: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ══════════════════════════════════════════════════════
# ROUTE 3: GET /analytics
# ══════════════════════════════════════════════════════
@router.get("/analytics")
def get_analytics(db: Session = Depends(get_db)):
    try:
        # Unique coins only
        subq = (
            db.query(func.max(Coin.id).label("max_id"))
            .group_by(Coin.coin_id)
            .subquery()
        )

        latest_coins = (
            db.query(Coin, AIResult)
            .filter(Coin.id.in_(subq))
            .join(AIResult, Coin.id == AIResult.coin_id)
            .all()
        )

        unique_count = len(latest_coins)
        s_counts = {"Bullish": 0, "Neutral": 0, "Bearish": 0}
        for _, ai in latest_coins:
            if ai.bert_label in s_counts:
                s_counts[ai.bert_label] += 1

        avgs = db.query(
            func.avg(AIResult.vader_score).label('avg_score'),
            func.avg(AIResult.bert_score).label('avg_conf'),
        ).first()

        # Most bullish/bearish by score — bert_label filter hataya (null fix)
        stable_syms = list(KNOWN_STABLECOINS)

        most_bullish = (
            db.query(Coin, AIResult)
            .filter(Coin.id.in_(subq))
            .join(AIResult, Coin.id == AIResult.coin_id)
            .filter(~Coin.symbol.in_(stable_syms))
            .order_by(desc(AIResult.vader_score))
            .first()
        )

        most_bearish = (
            db.query(Coin, AIResult)
            .filter(Coin.id.in_(subq))
            .join(AIResult, Coin.id == AIResult.coin_id)
            .filter(~Coin.symbol.in_(stable_syms))
            .order_by(AIResult.vader_score)
            .first()
        )

        total_alerts = db.query(Alert).count()

        alert_breakdown = db.query(
            Alert.alert_type,
            func.count(Alert.id).label('count')
        ).group_by(Alert.alert_type).all()
        alert_stats = {row.alert_type: row.count for row in alert_breakdown}

        logs = db.query(ProcessingLog).order_by(
            desc(ProcessingLog.started_at)
        ).limit(5).all()

        return {
            "status"  : "success",
            "overview": {
                "unique_coins"  : unique_count,
                "total_alerts"  : total_alerts,
                "bullish_coins" : s_counts["Bullish"],
                "neutral_coins" : s_counts["Neutral"],
                "bearish_coins" : s_counts["Bearish"],
            },
            "scores": {
                "avg_score"     : round(avgs.avg_score or 0, 4),
                "avg_confidence": round(avgs.avg_conf  or 0, 4),
            },
            "alert_breakdown": alert_stats,
            "top_coins": {
                "most_bullish": {
                    "name"      : most_bullish[0].name            if most_bullish else None,
                    "symbol"    : most_bullish[0].symbol          if most_bullish else None,
                    "price"     : most_bullish[0].current_price   if most_bullish else None,
                    "change_24h": f"{most_bullish[0].price_change_24h:+.2f}%" if most_bullish else None,
                    "score"     : most_bullish[1].vader_score     if most_bullish else None,
                },
                "most_bearish": {
                    "name"      : most_bearish[0].name            if most_bearish else None,
                    "symbol"    : most_bearish[0].symbol          if most_bearish else None,
                    "price"     : most_bearish[0].current_price   if most_bearish else None,
                    "change_24h": f"{most_bearish[0].price_change_24h:+.2f}%" if most_bearish else None,
                    "score"     : most_bearish[1].vader_score     if most_bearish else None,
                }
            },
            "pipeline_history": [
                {
                    "run"          : i + 1,
                    "status"       : log.status,
                    "coins_fetched": log.coins_fetched,
                    "coins_stored" : log.coins_stored,
                    "alerts_fired" : log.alerts_generated,
                    "started_at"   : str(log.started_at),
                    "duration_sec" : round(
                        (log.completed_at - log.started_at).total_seconds()
                        if log.completed_at and log.started_at else 0, 1
                    )
                }
                for i, log in enumerate(logs)
            ]
        }

    except Exception as e:
        api_logger.error(f"❌ /analytics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ══════════════════════════════════════════════════════
# ROUTE 4: GET /watchlist/search
# ══════════════════════════════════════════════════════
@router.get("/watchlist/search")
def search_coins(query: str, db: Session = Depends(get_db)):
    try:
        response = req.get(
            "https://api.coingecko.com/api/v3/search",
            params={"query": query},
            timeout=10
        )
        data  = response.json()
        coins = data.get("coins", [])[:20]
        return {
            "status" : "success",
            "query"  : query,
            "results": [
                {
                    "id"    : c["id"],
                    "name"  : c["name"],
                    "symbol": c["symbol"],
                    "thumb" : c.get("thumb", ""),
                    "rank"  : c.get("market_cap_rank", 999)
                }
                for c in coins
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ══════════════════════════════════════════════════════
# ROUTE 5: GET /watchlist/coin/{coin_id}
# ══════════════════════════════════════════════════════
@router.get("/watchlist/coin/{coin_id}")
def get_coin_detail(coin_id: str, db: Session = Depends(get_db)):
    try:
        response = req.get(
            f"https://api.coingecko.com/api/v3/coins/{coin_id}",
            params={
                "localization"  : False,
                "tickers"       : False,
                "market_data"   : True,
                "community_data": False,
                "sparkline"     : True
            },
            timeout=10
        )
        data = response.json()

        if "market_data" not in data:
            raise HTTPException(status_code=404, detail=f"Coin '{coin_id}' not found on CoinGecko")

        market    = data.get("market_data", {})
        price     = market.get("current_price", {}).get("usd", 0) or 0
        change    = market.get("price_change_percentage_24h", 0) or 0
        change_7d = market.get("price_change_percentage_7d",  0) or 0
        change_30d= market.get("price_change_percentage_30d", 0) or 0
        mktcap    = market.get("market_cap", {}).get("usd", 0) or 0
        volume    = market.get("total_volume", {}).get("usd", 0) or 0
        high24    = market.get("high_24h", {}).get("usd", 0) or 0
        low24     = market.get("low_24h", {}).get("usd", 0) or 0
        ath       = market.get("ath", {}).get("usd", 0) or 0
        ath_date  = market.get("ath_date", {}).get("usd", "")
        atl       = market.get("atl", {}).get("usd", 0) or 0
        sparkline = market.get("sparkline_7d", {}).get("price", [])

        # ── BUG FIX: Use BULLISH_THRESHOLD from ai_engine, not hardcoded 0.30 ──
        from app.services.ai_engine import BULLISH_THRESHOLD, BEARISH_THRESHOLD
        engine = AIEngine()
        final_score, signal_label, breakdown = engine._compute_final_score(
            price_change = change,
            volume       = volume,
            market_cap   = mktcap
        )

        if   final_score >= BULLISH_THRESHOLD: signal = "🟢 BUY"
        elif final_score <= BEARISH_THRESHOLD: signal = "🔴 SELL"
        else:                                  signal = "⚪ HOLD"

        # ── History from DB (last 48 snapshots) ──
        from sqlalchemy import desc as sa_desc
        history_rows = db.query(CoinHistory).filter(
            CoinHistory.coin_id == coin_id
        ).order_by(sa_desc(CoinHistory.recorded_at)).limit(48).all()

        # ── Technical Indicators from history ──
        hist_prices = [h.current_price for h in history_rows if h.current_price]
        hist_scores = [h.final_score   for h in history_rows if h.final_score is not None]

        tech = _compute_technicals(price, hist_prices, high24, low24)
        score_momentum = _compute_score_momentum(hist_scores)

        # ── ATH distance ──
        ath_drawdown = round(((price - ath) / ath) * 100, 2) if ath > 0 else None

        return {
            "status": "success",
            "coin"  : {
                "id"    : coin_id,
                "name"  : data.get("name"),
                "symbol": data.get("symbol", "").upper(),
                "image" : data.get("image", {}).get("small", ""),
            },
            "live_data": {
                "price"      : price,
                "change_24h" : f"{change:+.2f}%",
                "change_7d"  : f"{change_7d:+.2f}%",
                "change_30d" : f"{change_30d:+.2f}%",
                "market_cap" : mktcap,
                "volume_24h" : volume,
                "high_24h"   : high24,
                "low_24h"    : low24,
                "ath"        : ath,
                "ath_date"   : ath_date,
                "atl"        : atl,
                "ath_drawdown_pct": f"{ath_drawdown:+.2f}%" if ath_drawdown is not None else "N/A",
            },
            "ai_analysis": {
                "sentiment"      : signal_label,
                "final_score"    : final_score,
                "signal"         : signal,
                "score_breakdown": {
                    "price_momentum"  : breakdown["price_score"],
                    "volume_surge"    : breakdown["volume_score"],
                    "volatility_guard": breakdown["volatility_guard"]
                },
                "score_momentum" : score_momentum,   # is score getting better or worse?
            },
            "technicals": tech,
            "sparkline_7d": sparkline[-48:] if sparkline else [],
            "history": [
                {
                    "price"      : h.current_price,
                    "sentiment"  : h.sentiment,
                    "score"      : h.final_score,
                    "signal"     : h.signal,
                    "recorded_at": str(h.recorded_at)
                }
                for h in history_rows
            ]
        }

    except HTTPException:
        raise
    except Exception as e:
        api_logger.error(f"❌ /watchlist/coin/{coin_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ══════════════════════════════════════════════════════
# HELPER: Technical Indicators
# ══════════════════════════════════════════════════════
def _compute_technicals(
    current_price: float,
    hist_prices: list,
    high24: float,
    low24: float
) -> dict:
    """
    History prices se RSI, Support/Resistance, Trend compute karo.
    Requires at least 2 price points; gracefully degrades otherwise.
    """

    # ── RSI (14-period, Wilder's smoothing) ──
    rsi_value = None
    rsi_label = "N/A"
    if len(hist_prices) >= 3:
        prices = hist_prices[:14]   # most recent first → reverse for calc
        prices = list(reversed(prices))
        changes = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        gains  = [max(c, 0) for c in changes]
        losses = [abs(min(c, 0)) for c in changes]
        avg_g = sum(gains)  / len(gains)  if gains  else 0
        avg_l = sum(losses) / len(losses) if losses else 1e-9
        rs = avg_g / avg_l
        rsi_value = round(100 - (100 / (1 + rs)), 1)
        if   rsi_value >= 70: rsi_label = "Overbought ⚠️"
        elif rsi_value <= 30: rsi_label = "Oversold 🔥"
        else:                 rsi_label = "Normal ✅"

    # ── Support & Resistance from recent history ──
    support    = None
    resistance = None
    price_position_pct = None

    if hist_prices:
        support    = round(min(hist_prices), 4)
        resistance = round(max(hist_prices), 4)
        rng = resistance - support
        if rng > 0:
            price_position_pct = round(
                ((current_price - support) / rng) * 100, 1
            )

    # ── Trend Direction (based on last 5 snapshots) ──
    trend = "Sideways ↔"
    if len(hist_prices) >= 5:
        recent  = sum(hist_prices[:3]) / 3    # newest 3 avg
        older   = sum(hist_prices[2:5]) / 3   # older  3 avg
        delta   = ((recent - older) / older) * 100 if older > 0 else 0
        if   delta >  0.5: trend = "Uptrend ↑"
        elif delta < -0.5: trend = "Downtrend ↓"
        else:              trend = "Sideways ↔"

    # ── Intraday Range (how far current price is in today's range) ──
    intraday_position = None
    if high24 > 0 and low24 > 0 and (high24 - low24) > 0:
        intraday_position = round(
            ((current_price - low24) / (high24 - low24)) * 100, 1
        )

    return {
        "rsi": {
            "value": rsi_value,
            "label": rsi_label,
            "note" : "Based on DB history snapshots (10-min intervals)"
        },
        "support"   : support,
        "resistance": resistance,
        "price_position_pct": price_position_pct,   # 0% = at support, 100% = at resistance
        "trend"     : trend,
        "intraday_position_pct": intraday_position, # 0% = at today's low, 100% = at today's high
    }


# ══════════════════════════════════════════════════════
# HELPER: Score Momentum
# ══════════════════════════════════════════════════════
def _compute_score_momentum(hist_scores: list) -> dict:
    """
    Last few scores se check karo — score improve ho raha hai ya decline?
    Useful for Streamlit trend arrow / color indicator.
    """
    if len(hist_scores) < 3:
        return {"direction": "Unknown", "delta": None, "note": "Not enough history"}

    recent = sum(hist_scores[:3]) / 3
    older  = sum(hist_scores[3:6]) / 3 if len(hist_scores) >= 6 else hist_scores[-1]
    delta  = round(recent - older, 4)

    if   delta >  0.02: direction = "Improving ↑"
    elif delta < -0.02: direction = "Declining ↓"
    else:               direction = "Stable →"

    return {
        "direction"   : direction,
        "delta"       : delta,
        "recent_3_avg": round(recent, 4),
        "older_3_avg" : round(older, 4),
    }