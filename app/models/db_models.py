# ============================================================
# app/models/db_models.py
# PostgreSQL tables ki definition yahan hai
# ============================================================

from sqlalchemy import (
    create_engine, Column, String, Float,
    Integer, Boolean, Text, DateTime,
    ForeignKey, func
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from app.utils.config import settings
from app.utils.logger import db_logger

# ── Base class — sabhi tables isse inherit karengi ──
Base = declarative_base()

# ── Database Engine ──
engine = create_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,        # SQL queries terminal mein dikhao
    pool_pre_ping=True,         # connection alive check karo
    pool_size=5,                # 5 connections ready rakho
    max_overflow=10             # maximum 10 extra connections
)

# ── Session Factory ──
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# ============================================================
# TABLE 1: coins
# CoinGecko se fetch kiya hua processed data
# ============================================================
class Coin(Base):
    __tablename__ = "coins"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    coin_id         = Column(String(100), nullable=False)   # e.g. "bitcoin"
    name            = Column(String(200), nullable=False)   # e.g. "Bitcoin"
    symbol          = Column(String(20),  nullable=False)   # e.g. "BTC"
    current_price   = Column(Float,       nullable=False)
    market_cap      = Column(Float,       default=0)
    price_change_24h= Column(Float,       default=0)
    total_volume    = Column(Float,       default=0)
    description     = Column(Text,        default="")
    fetched_at      = Column(DateTime,    default=func.now())

    # Relationship — is coin ke AI results
    ai_results  = relationship("AIResult",  back_populates="coin")
    alerts      = relationship("Alert",     back_populates="coin")

    def __repr__(self):
        return f"<Coin {self.name} (${self.current_price})>"

# ============================================================
# TABLE 2: ai_results
# VADER + CryptoBERT sentiment results
# ============================================================
class AIResult(Base):
    __tablename__ = "ai_results"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    coin_id         = Column(Integer, ForeignKey("coins.id"), nullable=False)
    vader_label     = Column(String(20),  default="Neutral")
    vader_score     = Column(Float,       default=0.0)
    bert_label      = Column(String(20),  default="Neutral")
    bert_score      = Column(Float,       default=0.0)
    agreement       = Column(Boolean,     default=False)
    analyzed_at     = Column(DateTime,    default=func.now())

    # Relationship
    coin = relationship("Coin", back_populates="ai_results")

    def __repr__(self):
        return f"<AIResult coin_id={self.coin_id} vader={self.vader_label} bert={self.bert_label}>"

# ============================================================
# TABLE 3: alerts
# Generate hone wale saare alerts
# ============================================================
class Alert(Base):
    __tablename__ = "alerts"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    coin_id     = Column(Integer, ForeignKey("coins.id"), nullable=False)
    alert_type  = Column(String(50),  nullable=False)   # STRONG/MODERATE/PRICE_DROP
    reason      = Column(Text,        default="")
    vader_score = Column(Float,       default=0.0)
    bert_score  = Column(Float,       default=0.0)
    price       = Column(Float,       default=0.0)
    price_change= Column(Float,       default=0.0)
    confidence  = Column(String(20),  default="MEDIUM")
    action      = Column(Text,        default="")
    is_sent     = Column(Boolean,     default=False)
    created_at  = Column(DateTime,    default=func.now())

    # Relationship
    coin = relationship("Coin", back_populates="alerts")

    def __repr__(self):
        return f"<Alert {self.alert_type} coin_id={self.coin_id}>"

# ============================================================
# TABLE 4: processing_logs
# Har pipeline run ka record
# ============================================================
class ProcessingLog(Base):
    __tablename__ = "processing_logs"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    status          = Column(String(20),  default="started")  # started/success/failed
    coins_fetched   = Column(Integer,     default=0)
    coins_processed = Column(Integer,     default=0)
    coins_stored    = Column(Integer,     default=0)
    alerts_generated= Column(Integer,     default=0)
    error_message   = Column(Text,        default="")
    started_at      = Column(DateTime,    default=func.now())
    completed_at    = Column(DateTime,    nullable=True)

    def __repr__(self):
        return f"<ProcessingLog status={self.status} coins={self.coins_fetched}>"

# ============================================================
# TABLE 5: coin_history
# Har run ka snapshot — trends + charts ke liye
# ============================================================
class CoinHistory(Base):
    __tablename__ = "coin_history"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    coin_id       = Column(String(100), nullable=False, index=True)
    name          = Column(String(200), nullable=False)
    symbol        = Column(String(20),  nullable=False)
    current_price = Column(Float,       nullable=False)
    market_cap    = Column(Float,       default=0)
    price_change_24h = Column(Float,    default=0)
    sentiment     = Column(String(20),  default="Neutral")
    final_score   = Column(Float,       default=0.0)
    confidence    = Column(Float,       default=0.0)
    signal        = Column(String(10),  default="HOLD")
    recorded_at   = Column(DateTime,    default=func.now(), index=True)

# ============================================================
# Database utility functions
# ============================================================
def get_db():
    """
    FastAPI endpoints mein database session lene ke liye.
    Automatically close ho jaati hai request complete hone pe.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_tables():
    """
    Saari tables PostgreSQL mein banao.
    Agar already exist karti hain toh skip karo.
    """
    try:
        Base.metadata.create_all(bind=engine)
        db_logger.info("✅ All tables created successfully!")
        db_logger.info("   Tables: coins, ai_results, alerts, processing_logs")
    except Exception as e:
        db_logger.error(f"❌ Table creation failed: {e}")
        raise

def drop_tables():
    """
    Saari tables drop karo — sirf development mein use karo!
    """
    Base.metadata.drop_all(bind=engine)
    db_logger.warning("⚠️ All tables dropped!")