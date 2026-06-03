# ============================================================
# app/services/processor.py
# Raw data clean, normalize aur deduplicate karna
# ============================================================

import re
from datetime import datetime, date
from typing import List, Dict, Tuple
from sqlalchemy.orm import Session
from app.models.db_models import Coin
from app.utils.config import settings
from app.utils.logger import get_logger

logger = get_logger("processor")

class DataProcessor:
    """
    Raw CoinGecko data ko clean karke
    PostgreSQL mein save karne ke liye ready karta hai.
    """

    # ── Part 1: Clean single coin ──
    def _clean_coin(self, coin: Dict) -> Dict:
        """
        Ek coin ka data clean karo:
        - Null values fix karo
        - Types ensure karo
        - HTML tags remove karo
        - Symbol uppercase karo
        """
        return {
            'coin_id'         : str(coin.get('id', '')).lower().strip(),
            'name'            : str(coin.get('name', 'Unknown')).strip(),
            'symbol'          : str(coin.get('symbol', '')).upper().strip(),
            'current_price'   : float(coin.get('current_price', 0) or 0),
            'market_cap'      : float(coin.get('market_cap', 0) or 0),
            'price_change_24h': float(coin.get('price_change_percentage_24h', 0) or 0),
            'total_volume'    : float(coin.get('total_volume', 0) or 0),
            'description'     : self._clean_text(
                                    coin.get('description', '') or ''
                                )
        }

    # ── Part 2: Text cleaner ──
    def _clean_text(self, text: str) -> str:
        """HTML tags aur extra spaces remove karo"""
        # HTML tags remove
        text = re.sub(r'<[^>]+>', '', text)
        # Extra spaces clean
        text = re.sub(r'\s+', ' ', text)
        return text.strip()[:1000]

    # ── Part 3: Validate coin ──
    def _is_valid(self, coin: Dict) -> bool:
        """
        Coin valid hai ya nahi check karo.
        Invalid coins filter out ho jaate hain.
        """
        # coin_id hona chahiye
        if not coin.get('coin_id'):
            logger.warning(f"⚠️ Skipping — no coin_id")
            return False

        # Price zero nahi honi chahiye
        if coin.get('current_price', 0) <= 0:
            logger.warning(f"⚠️ Skipping {coin.get('name')} — zero price")
            return False

        # Market cap zero nahi hona chahiye
        if coin.get('market_cap', 0) <= 0:
            logger.warning(f"⚠️ Skipping {coin.get('name')} — zero market cap")
            return False

        return True



    # ── Part 5: Save to DB ──
    def _save_coin(self, coin: Dict, db: Session) -> Coin:
        """Clean coin ko database mein save karo"""
        db_coin = Coin(**coin)
        db.add(db_coin)
        db.commit()
        db.refresh(db_coin)
        return db_coin

    # ── Part 6: Main process function ──
        # ── Part 6: Main process function ──
    def process_coins(self, raw_coins, db):

        saved_coins = []

        stats = {
            'total': len(raw_coins),
            'cleaned': 0,
            'invalid': 0,
            'duplicates': 0,
            'saved': 0,
            'errors': 0
        }

        for raw_coin in raw_coins:
            try:
                cleaned = self._clean_coin(raw_coin)
                stats['cleaned'] += 1

                if not self._is_valid(cleaned):
                    stats['invalid'] += 1
                    continue

                # ── Check existing coin ──
                existing = db.query(Coin).filter(
                    Coin.coin_id == cleaned['coin_id']
                ).first()

                # ─────────────────────────────
                # UPDATE EXISTING COIN
                # ─────────────────────────────
                if existing:

                    existing.name             = cleaned['name']
                    existing.symbol           = cleaned['symbol']
                    existing.current_price    = cleaned['current_price']
                    existing.market_cap       = cleaned['market_cap']
                    existing.price_change_24h = cleaned['price_change_24h']
                    existing.total_volume     = cleaned['total_volume']
                    existing.description      = cleaned['description']
                    existing.fetched_at       = datetime.now()

                    db.commit()
                    db.refresh(existing)

                    saved_coins.append(existing)

                    stats['saved'] += 1

                    logger.info(
                        f"🔄 Updated: {cleaned['name']} "
                        f"(${cleaned['current_price']:,.4f})"
                    )

                # ─────────────────────────────
                # INSERT NEW COIN
                # ─────────────────────────────
                else:

                    saved_coin = self._save_coin(cleaned, db)

                    saved_coins.append(saved_coin)

                    stats['saved'] += 1

                    logger.info(
                        f"✅ Saved: {cleaned['name']} "
                        f"(${cleaned['current_price']:,.4f})"
                    )

            except Exception as e:

                stats['errors'] += 1

                logger.error(
                    f"❌ Error: {raw_coin.get('name', '?')}: {e}"
                )

                db.rollback()
                continue

        logger.info(
            f"✅ Processing done — "
            f"{stats['saved']} coins updated/saved"
        )

        return saved_coins, stats