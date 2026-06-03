# ============================================================
# app/utils/config.py
# All environment variables yahan se load hongi
# ============================================================

from pydantic_settings import BaseSettings
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # ── Database ──
    DATABASE_URL: str

    # ── CoinGecko ──
    COINGECKO_BASE_URL: str = "https://api.coingecko.com/api/v3"
    COINS_PER_PAGE: int     = 25
    TOTAL_PAGES: int        = 2

    # ── AI Model ──
    AI_MODEL: str           = "vader"
    SENTIMENT_THRESHOLD: float = -0.05
    BERT_MODEL: str         = "ElKulako/cryptobert"

    # ── Alerts ──
    PRICE_CHANGE_THRESHOLD: float = -5.0
    PRICE_SURGE_THRESHOLD: float  = 10.0

    # ── App ──
    APP_HOST: str  = "0.0.0.0"
    APP_PORT: int  = 8080
    DEBUG: bool    = True

    # ── HuggingFace ──
    HF_TOKEN: str  = ""

    # Scheduler related
    FETCH_INTERVAL_MINUTES: int = 10

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",           # extra fields ignore kar dega
        case_sensitive=False
    )



    #class Config:
        #env_file = ".env"

@lru_cache()
def get_settings() -> Settings:
    return Settings()

# Quick access
settings = get_settings()