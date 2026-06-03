# ============================================================
# app/utils/logger.py
# Poore project ka logging system yahan set hoga
# ============================================================

import logging
import os
from datetime import datetime

# ── Logs folder banao ──
os.makedirs("logs", exist_ok=True)

# ── Log file name — date ke saath ──
LOG_FILE = f"logs/crypto_alert_{datetime.now().strftime('%Y-%m-%d')}.log"

# ── Logger format ──
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

def get_logger(name: str) -> logging.Logger:
    """
    Har file apna logger legi is function se.
    Usage: logger = get_logger(__name__)
    """
    logger = logging.getLogger(name)

    # Agar already setup hai toh dobara mat karo
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # ── Handler 1: Terminal mein dikhao ──
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))

    # ── Handler 2: File mein save karo ──
    file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))

    # ── Dono handlers add karo ──
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger

# ── Pre-built loggers — directly use karo ──
api_logger      = get_logger("api")
db_logger       = get_logger("database")
ai_logger       = get_logger("ai_engine")
pipeline_logger = get_logger("pipeline")
alert_logger    = get_logger("alerts")