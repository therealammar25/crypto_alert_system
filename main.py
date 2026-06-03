# ============================================================
# main.py
# Application entry point — yahan se sab shuru hota hai
# ============================================================

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.models.db_models import create_tables
from app.utils.config import settings
from app.utils.logger import get_logger
from app.workers.pipeline import run_scheduler

logger = get_logger("main")


# ══════════════════════════════════════════════════════
# Startup & Shutdown events
# ══════════════════════════════════════════════════════
@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── App Starting ──
    logger.info("=" * 60)
    logger.info("🚀 Crypto Alert System Starting...")
    logger.info("=" * 60)

    try:
        # Database Tables
        logger.info("📦 Creating database tables...")
        create_tables()          # Agar yeh async hai to await create_tables() karo
        logger.info("✅ All tables created successfully!")

        # App Configuration Log
        logger.info(f"   Host               : {settings.APP_HOST}")
        logger.info(f"   Port               : {settings.APP_PORT}")
        logger.info(f"   Debug Mode         : {settings.DEBUG}")
        logger.info(f"   AI Model           : {settings.AI_MODEL}")
        logger.info(f"   Fetch Interval     : {settings.FETCH_INTERVAL_MINUTES} minutes")

        # ── Start Scheduler ──
        logger.info("⏰ Starting Auto Scheduler...")
        asyncio.create_task(
            run_scheduler(interval_minutes=settings.FETCH_INTERVAL_MINUTES)
        )
        logger.info(f"✅ Scheduler started (every {settings.FETCH_INTERVAL_MINUTES} minutes)")

    except Exception as e:
        logger.error(f"❌ Startup Error: {e}", exc_info=True)
        raise

    logger.info("=" * 60)
    logger.info("✅ Crypto Alert System is Ready!")
    logger.info("=" * 60)

    yield   # Application runs here

    # ── Shutdown ──
    logger.info("👋 Shutting down Crypto Alert System...")


# ══════════════════════════════════════════════════════
# FastAPI App Instance
# ══════════════════════════════════════════════════════
app = FastAPI(
    title="🚀 Crypto Alert System",
    description="""
    Intelligent Crypto Data Processing & Alert System

    Features:
    - Live CoinGecko Data
    - AI Sentiment Analysis
    - Smart Alert Generation
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(router, prefix="/api/v1")


# Health Check
@app.get("/")
def root():
    return {
        "app": "Crypto Alert System",
        "version": "1.0.0",
        "status": "running ✅",
        "docs": "/docs"
    }


# ══════════════════════════════════════════════════════
# Run (Development)
# ══════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG,
        log_level="info"
    )