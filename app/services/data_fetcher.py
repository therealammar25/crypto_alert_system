# ============================================================
# app/services/data_fetcher.py
# CoinGecko API se data fetch karna
# ============================================================

import time
import re
import asyncio
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import List, Dict
from app.utils.config import settings
from app.utils.logger import api_logger

class DataFetcher:
    """
    CoinGecko API se data fetch karta hai.
    Retry, rate limiting, pagination sab handle karta hai.
    """

    def __init__(self):
        self.base_url = settings.COINGECKO_BASE_URL
        self.session  = self._create_session()
        api_logger.info("DataFetcher initialized!")

    # ── Part 1: Session with retry ──
    def _create_session(self) -> requests.Session:
        """Auto-retry session banao"""
        session = requests.Session()
        retry   = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.headers.update({
            "Accept": "application/json",
            "User-Agent": "CryptoAlertSystem/1.0"
        })
        return session

    # ── Part 2: Single page fetch ──
    def _fetch_page(self, page: int) -> List[Dict]:
        """Ek page ke coins fetch karo"""
        try:
            api_logger.info(f"Fetching page {page}...")
            response = self.session.get(
                f"{self.base_url}/coins/markets",
                params={
                    "vs_currency" : "usd",
                    "order"       : "market_cap_desc",
                    "per_page"    : settings.COINS_PER_PAGE,
                    "page"        : page,
                    "sparkline"   : False
                },
                timeout=10
            )
            response.raise_for_status()
            coins = response.json()
            api_logger.info(f"✅ Page {page}: Got {len(coins)} coins")
            return coins

        except requests.exceptions.Timeout:
            api_logger.error(f"❌ Page {page}: Timeout!")
            return []

        except requests.exceptions.HTTPError as e:
            api_logger.error(f"❌ Page {page}: HTTP Error {e}")
            return []

        except Exception as e:
            api_logger.error(f"❌ Page {page}: Unexpected error {e}")
            return []

    # ── Part 3: Description builder ──
    def _make_description(self, coin: Dict) -> str:
        """Price data se meaningful description banao"""
        price_change = coin.get('price_change_percentage_24h', 0) or 0
        market_cap   = coin.get('market_cap', 0) or 0
        volume       = coin.get('total_volume', 0) or 0
        price        = coin.get('current_price', 0) or 0

        if   price_change >  10: trend = "showing extremely strong bullish momentum with massive gains"
        elif price_change >   5: trend = "experiencing strong bullish movement and very positive sentiment"
        elif price_change >   2: trend = "showing moderate positive gains and bullish activity"
        elif price_change >   0: trend = "slightly bullish with minor positive movement"
        elif price_change >  -2: trend = "relatively stable with slight bearish pressure"
        elif price_change >  -5: trend = "facing moderate bearish decline and selling pressure"
        elif price_change > -10: trend = "experiencing significant bearish movement and losses"
        else:                    trend = "under severe bearish pressure with major losses"

        vol_ratio = volume / market_cap if market_cap > 0 else 0
        if   vol_ratio > 0.3: vol_text = "with extremely high trading volume"
        elif vol_ratio > 0.1: vol_text = "with high trading volume"
        else:                 vol_text = "with moderate trading volume"

        return (
            f"{coin['name']} ({coin['symbol'].upper()}) is a cryptocurrency "
            f"currently trading at ${price:,.6f} USD, {trend}. "
            f"Market capitalization is ${market_cap:,.0f} USD, {vol_text}. "
            f"Price change in last 24 hours: {price_change:+.2f}%."
        )

    # ── Part 4: Main fetch function ──
    async def fetch_all_coins(self) -> List[Dict]:
        """
        Saare pages se coins fetch karo.
        Async function — pipeline mein await se call hoga.
        """
        all_coins = []

        api_logger.info("="*50)
        api_logger.info("🚀 Starting CoinGecko fetch...")
        api_logger.info("="*50)

        for page in range(1, settings.TOTAL_PAGES + 1):
            coins = self._fetch_page(page)

            if not coins:
                api_logger.warning(f"⚠️ Page {page} empty — stopping!")
                break

            # Description add karo
            for coin in coins:
                coin['description'] = self._make_description(coin)

            all_coins.extend(coins)

            # Rate limiting
            if page < settings.TOTAL_PAGES:
                api_logger.info(f"⏳ Rate limit wait 1.5s...")
                await asyncio.sleep(1.5)

        api_logger.info(f"✅ Total fetched: {len(all_coins)} coins")
        return all_coins