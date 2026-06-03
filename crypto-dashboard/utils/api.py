# ============================================================
# utils/api.py
# FastAPI backend ke saath saare calls yahan centralized hain
# ============================================================

import requests
import streamlit as st
from typing import Optional

TIMEOUT = 12


def _base() -> str:
    return st.session_state.get("api_base_url", "http://127.0.0.1:8080/api/v1")


@st.cache_data(ttl=60)
def get_market_snapshot(sentiment: Optional[str] = None, search: Optional[str] = None) -> dict:
    params = {}
    if sentiment and sentiment != "All":
        params["sentiment"] = sentiment
    if search:
        params["search"] = search
    try:
        r = requests.get(f"{_base()}/market-snapshot", params=params, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


@st.cache_data(ttl=30)
def get_alerts(limit: int = 50, latest_run_only: bool = False) -> dict:
    try:
        r = requests.get(
            f"{_base()}/alerts",
            params={"limit": limit, "latest_run_only": latest_run_only},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


@st.cache_data(ttl=30)
def get_analytics() -> dict:
    try:
        r = requests.get(f"{_base()}/analytics", timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


@st.cache_data(ttl=120)
def search_coins(query: str) -> dict:
    """Search coins via CoinGecko (direct) for the explorer page"""
    try:
        r = requests.get(
            "https://api.coingecko.com/api/v3/search",
            params={"query": query},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        raw = r.json().get("coins", [])
        return {"results": raw[:10]}
    except Exception as e:
        return {"error": str(e)}


@st.cache_data(ttl=60)
def get_coin_detail(coin_id: str) -> dict:
    try:
        r = requests.get(f"{_base()}/watchlist/coin/{coin_id}", timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}