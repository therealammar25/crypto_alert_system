# ============================================================
# app/workers/pipeline.py
# ============================================================

import asyncio
from datetime import datetime
from sqlalchemy.orm import Session
from app.services.data_fetcher import DataFetcher
from app.services.processor import DataProcessor
from app.services.ai_engine import AIEngine
from app.services.notifier import Notifier
from app.services.fng_engine import compute_fng
from app.models.db_models import ProcessingLog, SessionLocal, CoinHistory
from app.utils.logger import pipeline_logger

fetcher   = DataFetcher()
processor = DataProcessor()
ai_engine = AIEngine()
notifier  = Notifier()


async def run_pipeline() -> dict:

    pipeline_logger.info("\n" + "="*60)
    pipeline_logger.info("🚀 PIPELINE STARTED")
    pipeline_logger.info(f"   Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    pipeline_logger.info("="*60)

    db: Session = SessionLocal()

    log = ProcessingLog(status="started")
    db.add(log)
    db.commit()

    result = {
        'status'          : 'started',
        'coins_fetched'   : 0,
        'coins_saved'     : 0,
        'alerts_generated': 0,
        'fng'             : None,
        'error'           : None
    }

    try:
        # ── STEP 1: FETCH ──
        pipeline_logger.info("\n📡 STEP 1: Fetching data...")
        raw_coins = await fetcher.fetch_all_coins()

        if not raw_coins:
            raise Exception("No coins fetched from CoinGecko!")

        result['coins_fetched'] = len(raw_coins)
        pipeline_logger.info(f"✅ Step 1 done — {len(raw_coins)} coins fetched")

        # ── STEP 2: PROCESS ──
        pipeline_logger.info("\n🔄 STEP 2: Processing data...")
        saved_coins, process_stats = processor.process_coins(raw_coins, db)

        if not saved_coins:
            pipeline_logger.warning("⚠️ No coins from processor — using raw data")
            saved_coins = []
            for c in raw_coins:
                obj = type("CoinObj", (), {
                    "id"             : None,
                    "coin_id"        : c.get("id"),
                    "name"           : c.get("name"),
                    "symbol"         : c.get("symbol", "").upper(),
                    "current_price"  : c.get("current_price", 0),
                    "market_cap"     : c.get("market_cap", 0),
                    "price_change_24h": c.get("price_change_percentage_24h", 0),
                    "description"    : c.get("description", ""),
                })()
                saved_coins.append(obj)

        result['coins_saved'] = len(saved_coins)
        pipeline_logger.info(f"✅ Step 2 done — {len(saved_coins)} coins ready")

        # ── STEP 3: AI ANALYSIS ──
        pipeline_logger.info("\n🤖 STEP 3: Running AI analysis...")
        ai_results, ai_stats = ai_engine.analyze_all_coins(saved_coins, db)
        pipeline_logger.info(f"✅ Step 3 done — {len(ai_results)} coins analyzed")

        # ── STEP 3.5: FEAR & GREED INDEX ──
        pipeline_logger.info("\n📊 STEP 3.5: Computing Fear & Greed Index...")
        fng = compute_fng(saved_coins, ai_results)
        result['fng'] = fng
        pipeline_logger.info(
            f"✅ F&G done — Score: {fng['score']} → {fng['display']}"
        )

        # ── STEP 4: HISTORY SNAPSHOT ──
        pipeline_logger.info("\n📊 STEP 4: Saving history snapshots...")
        for coin, ai_result in zip(saved_coins, ai_results):
            if   ai_result.bert_label == "Bullish": sig = "BUY"
            elif ai_result.bert_label == "Bearish": sig = "SELL"
            else:                                   sig = "HOLD"

            history = CoinHistory(
                coin_id          = coin.coin_id,
                name             = coin.name,
                symbol           = coin.symbol,
                current_price    = coin.current_price,
                market_cap       = coin.market_cap,
                price_change_24h = coin.price_change_24h,
                sentiment        = ai_result.bert_label,
                final_score      = ai_result.vader_score,
                confidence       = ai_result.bert_score,
                signal           = sig
            )
            db.add(history)
        db.commit()
        pipeline_logger.info(f"✅ Step 4 done — {len(saved_coins)} snapshots saved")

        # ── STEP 5: ALERTS ──
        pipeline_logger.info("\n🚨 STEP 5: Generating alerts...")
        alerts, alert_stats = notifier.process_alerts(
            saved_coins, ai_results, db
        )
        result['alerts_generated'] = len(alerts)
        pipeline_logger.info(f"✅ Step 5 done — {len(alerts)} alerts generated")

        # ── SUCCESS ──
        result['status'] = 'success'
        _update_log(log, db, result, process_stats, alert_stats)

        pipeline_logger.info("\n" + "="*60)
        pipeline_logger.info("✅ PIPELINE COMPLETED!")
        pipeline_logger.info(f"   Fetched  : {result['coins_fetched']}")
        pipeline_logger.info(f"   Saved    : {result['coins_saved']}")
        pipeline_logger.info(f"   Alerts   : {result['alerts_generated']}")
        pipeline_logger.info("="*60)

        return result

    except Exception as e:
        result['status'] = 'failed'
        result['error']  = str(e)
        pipeline_logger.error(f"\n❌ PIPELINE FAILED: {e}")
        log.status        = 'failed'
        log.error_message = str(e)
        log.completed_at  = datetime.now()
        db.commit()
        return result

    finally:
        db.close()
        pipeline_logger.info("🔒 DB session closed")


def _update_log(log, db, result, process_stats=None, alert_stats=None):
    log.status           = result['status']
    log.coins_fetched    = result['coins_fetched']
    log.coins_stored     = result['coins_saved']
    log.alerts_generated = result['alerts_generated']
    log.completed_at     = datetime.now()
    if process_stats:
        log.coins_processed = process_stats.get('cleaned', 0)
    if alert_stats:
        log.alerts_generated = alert_stats.get('total_alerts', 0)
    db.commit()
    pipeline_logger.info("💾 Processing log updated")


async def run_scheduler(interval_minutes: int = 10):
    pipeline_logger.info(
        f"⏰ Scheduler started — every {interval_minutes} min"
    )
    while True:
        pipeline_logger.info("⏰ Scheduler triggered pipeline...")
        await run_pipeline()
        pipeline_logger.info(
            f"😴 Next run in {interval_minutes} minutes..."
        )
        await asyncio.sleep(interval_minutes * 60)