# ============================================================
# pages/3_Coin_Explorer.py
# FIX: When DB history empty → fetch live 30d OHLC from CoinGecko
# ============================================================

import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
from utils.api import search_coins, get_coin_detail
from utils.charts import price_history_chart, score_history_chart, sparkline_chart, rsi_gauge, _hex_rgba
from utils.theme import get_theme, inject_css

st.set_page_config(page_title="Coin Explorer", page_icon="🔍", layout="wide")

t = get_theme(st.session_state.get("theme", "🌑 Dark"))
inject_css(t)

tp_s = t["text_primary"]; tm_s = t["text_muted"]; ts_s = t["text_secondary"]
ab_s = t["accent_blue"];  cg_s = t["card_border"]

# ── Shared Sidebar ────────────────────────────────────
st.markdown(f"""<style>
[data-testid="stSidebarNav"] {{ display: none !important; }}
.nav-link {{
    display:flex;align-items:center;gap:10px;padding:8px 12px;
    border-radius:8px;text-decoration:none !important;
    color:{ts_s} !important;font-size:0.88rem;font-weight:500;
    transition:background 0.15s;margin-bottom:2px;
}}
.nav-link:hover {{ background:{cg_s};color:{tp_s} !important; }}
.nav-link.active {{
    background:{ab_s}20;border-left:3px solid {ab_s};
    color:{tp_s} !important;font-weight:700;padding-left:9px;
}}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown(
        f"<div style='text-align:center;padding:1.4rem 0 1rem'>"
        f"<div style='font-size:2.4rem'>🚀</div>"
        f"<div style='color:{tp_s};font-size:1.15rem;font-weight:800;margin-top:6px'>Crypto Alert</div>"
        f"<div style='color:{tm_s};font-size:0.7rem;margin-top:3px'>Powered by CoinGecko + AI</div>"
        f"</div>", unsafe_allow_html=True)
    st.markdown(f"<hr style='border:none;border-top:1px solid {cg_s};margin:0 0 0.4rem'>",
                unsafe_allow_html=True)
    for _href, _icon, _label, _active in [
        ("/",                "🏠", "Home",           False),
        ("/Market_Overview", "📊", "Market Overview", False),
        ("/Alerts",          "🚨", "Alerts",          False),
        ("/Coin_Explorer",   "🔍", "Coin Explorer",   True),
    ]:
        _cls = "nav-link active" if _active else "nav-link"
        st.markdown(f"<a href='{_href}' target='_self' class='{_cls}'>"
                    f"<span style='font-size:1rem'>{_icon}</span><span>{_label}</span></a>",
                    unsafe_allow_html=True)
    st.markdown(f"<hr style='border:none;border-top:1px solid {cg_s};margin:0.5rem 0'>",
                unsafe_allow_html=True)


TIMEOUT = 10

# ── Helpers ──────────────────────────────────────────
def _color_change(val: str) -> str:
    try:
        v = float(val.replace("%","").replace("+",""))
        if v > 0: return f'<span class="price-up">{val}</span>'
        if v < 0: return f'<span class="price-down">{val}</span>'
    except Exception:
        pass
    return f'<span class="price-flat">{val}</span>'


def _fmt_large(v: float) -> str:
    if v >= 1e12: return f"${v/1e12:.2f}T"
    if v >= 1e9:  return f"${v/1e9:.2f}B"
    if v >= 1e6:  return f"${v/1e6:.2f}M"
    return f"${v:,.2f}"


def _badge(signal: str) -> str:
    s = signal.upper()
    if "BUY"  in s: return f'<span class="badge-buy" style="font-size:1rem;padding:4px 16px">🟢 BUY</span>'
    if "SELL" in s: return f'<span class="badge-sell" style="font-size:1rem;padding:4px 16px">🔴 SELL</span>'
    return f'<span class="badge-hold" style="font-size:1rem;padding:4px 16px">⚪ HOLD</span>'


# ── FIX 4: Fetch live 30d OHLC from CoinGecko ────────
@st.cache_data(ttl=300)
def fetch_live_ohlc(coin_id: str, days: int = 30) -> pd.DataFrame:
    """Fetch OHLC candle data directly from CoinGecko"""
    try:
        r = requests.get(
            f"https://api.coingecko.com/api/v3/coins/{coin_id}/ohlc",
            params={"vs_currency": "usd", "days": days},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
        if not data:
            return pd.DataFrame()
        df = pd.DataFrame(data, columns=["timestamp", "open", "high", "low", "close"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        return df
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300)
def fetch_market_chart(coin_id: str, days: int = 30) -> pd.DataFrame:
    """Fetch price line chart from CoinGecko market_chart endpoint"""
    try:
        r = requests.get(
            f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart",
            params={"vs_currency": "usd", "days": days, "interval": "daily"},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        raw = r.json().get("prices", [])
        if not raw:
            return pd.DataFrame()
        df = pd.DataFrame(raw, columns=["timestamp", "price"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        return df
    except Exception:
        return pd.DataFrame()


def candlestick_chart(df: pd.DataFrame, coin_name: str, t: dict) -> go.Figure:
    """Plotly candlestick chart from OHLC data"""
    if df.empty:
        return None

    increasing_color = t["accent_green"]
    decreasing_color = t["accent_red"]

    fig = go.Figure(go.Candlestick(
        x=df["timestamp"],
        open=df["open"], high=df["high"],
        low=df["low"],   close=df["close"],
        increasing_line_color=increasing_color,
        decreasing_line_color=decreasing_color,
        increasing_fillcolor=_hex_rgba(increasing_color, 0.7),
        decreasing_fillcolor=_hex_rgba(decreasing_color, 0.7),
        name="OHLC",
        hovertext=[
            f"O: ${o:,.4f}<br>H: ${h:,.4f}<br>L: ${l:,.4f}<br>C: ${c:,.4f}"
            for o, h, l, c in zip(df["open"], df["high"], df["low"], df["close"])
        ],
    ))
    fig.update_layout(
        title=dict(text=f"{coin_name} — 30d Candlestick", font=dict(color=t["text_secondary"], size=13)),
        paper_bgcolor=t["card_bg"],
        plot_bgcolor=t["chart_bg"],
        font_color=t["text_primary"],
        height=320,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis=dict(
            gridcolor=t["chart_grid"], color=t["text_muted"],
            rangeslider=dict(visible=False),
        ),
        yaxis=dict(gridcolor=t["chart_grid"], color=t["text_muted"], tickprefix="$"),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
        hovermode="x unified",
    )
    return fig


def line_chart_from_df(df: pd.DataFrame, coin_name: str, t: dict) -> go.Figure:
    """Fallback line chart if OHLC not available"""
    if df.empty:
        return None

    color = t["chart_line"]
    first, last = df["price"].iloc[0], df["price"].iloc[-1]
    color = t["accent_green"] if last >= first else t["accent_red"]

    fig = go.Figure(go.Scatter(
        x=df["timestamp"], y=df["price"],
        mode="lines",
        name="Price",
        line=dict(color=color, width=2),
        fill="tozeroy",
        fillcolor=_hex_rgba(color, 0.09),
        hovertemplate="<b>$%{y:,.4f}</b><br>%{x|%b %d}<extra></extra>",
    ))
    fig.update_layout(
        title=dict(text=f"{coin_name} — 30d Price", font=dict(color=t["text_secondary"], size=13)),
        paper_bgcolor=t["card_bg"],
        plot_bgcolor=t["chart_bg"],
        font_color=t["text_primary"],
        height=300,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis=dict(gridcolor=t["chart_grid"], color=t["text_muted"]),
        yaxis=dict(gridcolor=t["chart_grid"], color=t["text_muted"], tickprefix="$"),
        hovermode="x unified",
    )
    return fig


# ══════════════════════════════════════════════════════
# Page Header
# ══════════════════════════════════════════════════════
st.markdown(f"<h2 style='color:{t['text_primary']};margin:0'>🔍 Coin Explorer</h2>",
            unsafe_allow_html=True)
st.caption("Search any coin → get live AI analysis, technicals, and price charts")
st.divider()

# ══════════════════════════════════════════════════════
# Step 1 — Search
# ══════════════════════════════════════════════════════
st.markdown("<div class='section-header'>Step 1 — Search a coin</div>", unsafe_allow_html=True)

search_col, _ = st.columns([3, 4])
with search_col:
    query = st.text_input(
        "Search",
        placeholder="e.g. bitcoin, ETH, solana…",
        label_visibility="collapsed",
        key="explorer_search",
    )

if not query:
    st.markdown(
        f"<p style='color:{t['text_muted']};font-size:0.88rem'>"
        f"Type a coin name or symbol above to begin.</p>",
        unsafe_allow_html=True,
    )
    st.stop()

with st.spinner("Searching…"):
    results = search_coins(query)

if "error" in results:
    st.error(f"Search failed: {results['error']}")
    st.stop()

coins_found = results.get("results", [])
if not coins_found:
    st.warning(f"No results for **{query}**. Try a different name or symbol.")
    st.stop()

# ══════════════════════════════════════════════════════
# Step 2 — Select coin
# ══════════════════════════════════════════════════════
st.divider()
st.markdown("<div class='section-header'>Step 2 — Select a coin</div>", unsafe_allow_html=True)

display_results = coins_found[:5]
result_cols = st.columns(min(len(display_results), 5))

for col, coin in zip(result_cols, display_results):
    cid    = coin.get("id", "")
    name   = coin.get("name", "—")
    symbol = coin.get("symbol", "").upper()
    thumb  = coin.get("thumb", "")
    rank   = coin.get("market_cap_rank") or "—"

    with col:
        img_html = (
            f"<img src='{thumb}' style='width:32px;height:32px;"
            f"border-radius:50%;margin-bottom:6px'><br>" if thumb else ""
        )
        tp = t["text_primary"]
        tm = t["text_muted"]
        cb = t["card_bg"]
        cbr= t["card_border"]
        st.markdown(
            f"<div class='crypto-card' style='text-align:center;padding:0.8rem 0.5rem'>"
            f"{img_html}"
            f"<div style='color:{tp};font-weight:700;font-size:0.9rem'>{name}</div>"
            f"<div style='color:{tm};font-size:0.78rem'>{symbol}</div>"
            f"<div style='color:{tm};font-size:0.72rem;margin-top:2px'>Rank #{rank}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        if st.button(f"View {symbol}", key=f"select_{cid}", use_container_width=True):
            st.session_state["selected_coin_id"]   = cid
            st.session_state["selected_coin_name"] = name

# ══════════════════════════════════════════════════════
# Step 3 — Coin Detail
# ══════════════════════════════════════════════════════
selected_id   = st.session_state.get("selected_coin_id")
selected_name = st.session_state.get("selected_coin_name", selected_id)

if not selected_id:
    st.stop()

st.divider()
st.markdown(
    f"<div class='section-header'>Step 3 — {selected_name} Detail</div>",
    unsafe_allow_html=True,
)

with st.spinner(f"Fetching {selected_name} data…"):
    detail = get_coin_detail(selected_id)

if "error" in detail:
    st.error(f"Failed to load coin data: {detail['error']}")
    st.stop()

live      = detail.get("live_data", {})
ai        = detail.get("ai_analysis", {})
tech      = detail.get("technicals", {})
history   = detail.get("history", [])
spark     = detail.get("sparkline_7d", [])
coin_meta = detail.get("coin", {})

price  = live.get("price", 0)
pfmt   = f"${price:,.4f}" if price < 10 else f"${price:,.2f}"
tp     = t["text_primary"]
tm     = t["text_muted"]
ts     = t["text_secondary"]

# ── Top bar ───────────────────────────────────────────
top_l, top_r = st.columns([5, 2])
with top_l:
    img = coin_meta.get("image","")
    img_tag = (
        f"<img src='{img}' style='width:36px;height:36px;"
        f"border-radius:50%;vertical-align:middle;margin-right:10px'>"
        if img else ""
    )
    st.markdown(
        f"<div style='display:flex;align-items:center;gap:10px;margin-bottom:0.3rem'>"
        f"{img_tag}"
        f"<span style='color:{tp};font-size:1.5rem;font-weight:800'>{coin_meta.get('name','—')}</span>"
        f"<span style='color:{tm};font-size:1rem'>{coin_meta.get('symbol','').upper()}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<div style='font-size:2rem;font-weight:800;color:{tp}'>{pfmt} "
        f"&nbsp;{_color_change(live.get('change_24h','0%'))}</div>",
        unsafe_allow_html=True,
    )
with top_r:
    st.markdown(
        f"<div style='text-align:right;padding-top:1rem'>{_badge(ai.get('signal','HOLD'))}</div>",
        unsafe_allow_html=True,
    )
    score_m = ai.get("score_momentum", {})
    if score_m:
        dir_color = (
            t["accent_green"] if "↑" in score_m.get("direction","")
            else t["accent_red"] if "↓" in score_m.get("direction","")
            else t["neutral"]
        )
        st.markdown(
            f"<div style='text-align:right;margin-top:6px'>"
            f"<small style='color:{dir_color};font-weight:600'>"
            f"Score {score_m.get('direction','—')}</small></div>",
            unsafe_allow_html=True,
        )

st.divider()

# ══════════════════════════════════════════════════════
# Tabs
# ══════════════════════════════════════════════════════
tab1, tab2, tab3 = st.tabs(["📋 Overview", "📈 Charts", "🔧 Technicals"])

# ── Tab 1: Overview ───────────────────────────────────
with tab1:
    col_live, col_ai = st.columns(2)

    with col_live:
        st.markdown("<div class='section-header'>Live Market Data</div>", unsafe_allow_html=True)
        fields = [
            ("Price",        pfmt),
            ("24h Change",   live.get("change_24h","—")),
            ("7d Change",    live.get("change_7d","—")),
            ("30d Change",   live.get("change_30d","—")),
            ("Market Cap",   _fmt_large(live.get("market_cap",0))),
            ("Volume 24h",   _fmt_large(live.get("volume_24h",0))),
            ("24h High",     f"${live.get('high_24h',0):,.2f}"),
            ("24h Low",      f"${live.get('low_24h',0):,.2f}"),
            ("ATH",          f"${live.get('ath',0):,.2f}"),
            ("ATH Drawdown", live.get("ath_drawdown_pct","—")),
        ]
        cb  = t["card_border"]
        for label, val in fields:
            colored_labels = ("24h Change","7d Change","30d Change","ATH Drawdown")
            try:
                is_pct = "%" in str(val) and label in colored_labels
                disp = (
                    _color_change(val)
                    if is_pct
                    else f"<span style='color:{tp};font-weight:600'>{val}</span>"
                )
            except Exception:
                disp = f"<span style='color:{tp}'>{val}</span>"

            st.markdown(
                f"<div style='display:flex;justify-content:space-between;padding:5px 0;"
                f"border-bottom:1px solid {cb}'>"
                f"<span style='color:{tm};font-size:0.82rem'>{label}</span>"
                f"{disp}</div>",
                unsafe_allow_html=True,
            )

    with col_ai:
        st.markdown("<div class='section-header'>AI Analysis</div>", unsafe_allow_html=True)
        sig   = ai.get("signal","HOLD")
        score = ai.get("final_score",0)
        sent  = ai.get("sentiment","Neutral")
        sig_color = (
            t["accent_green"] if "BUY" in sig
            else t["accent_red"] if "SELL" in sig
            else t["neutral"]
        )
        st.markdown(
            f"<div class='crypto-card' style='text-align:center;border-color:{sig_color}44'>"
            f"<div style='font-size:1.8rem'>{_badge(sig)}</div>"
            f"<div style='color:{tm};font-size:0.78rem;margin-top:6px'>"
            f"Sentiment: <b style='color:{sig_color}'>{sent}</b></div>"
            f"<div style='color:{ts};font-size:0.88rem;margin-top:4px'>"
            f"Score: <b style='color:{sig_color}'>{score:+.4f}</b></div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        bd = ai.get("score_breakdown", {})
        if bd:
            st.markdown("<div class='section-header' style='margin-top:1rem'>Score Breakdown</div>",
                        unsafe_allow_html=True)
            for k, v in bd.items():
                bar_w = int(abs(v) * 100)
                bc    = t["accent_green"] if v >= 0 else t["accent_red"]
                label = k.replace("_"," ").title()
                cb    = t["card_border"]
                st.markdown(
                    f"<div style='margin-bottom:6px'>"
                    f"<div style='display:flex;justify-content:space-between'>"
                    f"<span style='color:{tm};font-size:0.78rem'>{label}</span>"
                    f"<span style='color:{ts};font-size:0.78rem'>{v:+.4f}</span>"
                    f"</div><div style='width:100%;background:{cb};"
                    f"border-radius:4px;height:5px;margin-top:2px'>"
                    f"<div style='width:{bar_w}%;background:{bc};"
                    f"border-radius:4px;height:5px'></div></div></div>",
                    unsafe_allow_html=True,
                )
        sm = ai.get("score_momentum", {})
        if sm and sm.get("direction") != "Unknown":
            dir_  = sm.get("direction","—")
            delta = sm.get("delta", 0)
            dc    = (
                t["accent_green"] if "↑" in dir_
                else t["accent_red"] if "↓" in dir_
                else t["neutral"]
            )
            cb = t["card_border"]
            st.markdown(
                f"<div class='crypto-card' style='margin-top:0.8rem'>"
                f"<span style='color:{tm};font-size:0.78rem;text-transform:uppercase'>Score Trend</span><br>"
                f"<span style='color:{dc};font-weight:700;font-size:1.1rem'>{dir_}</span>"
                f"<span style='color:{tm};font-size:0.8rem;margin-left:8px'>Δ {delta:+.4f}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )

# ── Tab 2: Charts ─────────────────────────────────────
with tab2:
    coin_name = coin_meta.get("name", selected_id)

    # ── Chart type selector ──
    chart_days = st.select_slider(
        "Time Range",
        options=[7, 14, 30, 90],
        value=30,
        format_func=lambda x: f"{x}d",
    )

    # ── Sparkline (7d from API) ──
    if spark:
        st.markdown("<div class='section-header'>7-Day Sparkline</div>", unsafe_allow_html=True)
        st.plotly_chart(
            sparkline_chart(spark, t),
            use_container_width=True,
            config={"displayModeBar": False},
        )

    # ── FIX 4: Candlestick from CoinGecko (always available) ──
    st.markdown(
        f"<div class='section-header'>{chart_days}d Candlestick (Live from CoinGecko)</div>",
        unsafe_allow_html=True,
    )
    with st.spinner(f"Fetching {chart_days}d OHLC data…"):
        ohlc_df = fetch_live_ohlc(selected_id, days=chart_days)

    if not ohlc_df.empty:
        fig_candle = candlestick_chart(ohlc_df, coin_name, t)
        if fig_candle:
            st.plotly_chart(fig_candle, use_container_width=True,
                            config={"displayModeBar": False})
    else:
        # Fallback to line chart
        st.info("Candlestick unavailable (CoinGecko free tier limit). Showing line chart.")
        with st.spinner("Fetching price data…"):
            mdf = fetch_market_chart(selected_id, days=chart_days)
        if not mdf.empty:
            fig_line = line_chart_from_df(mdf, coin_name, t)
            if fig_line:
                st.plotly_chart(fig_line, use_container_width=True,
                                config={"displayModeBar": False})
        else:
            st.warning("Live chart data unavailable. Try again in a few seconds.")

    # ── DB History charts (if available) ──
    if history:
        st.markdown("<div class='section-header'>DB History — Price Snapshots</div>",
                    unsafe_allow_html=True)
        st.plotly_chart(
            price_history_chart(history, coin_name, t),
            use_container_width=True,
            config={"displayModeBar": False},
        )
        st.plotly_chart(
            score_history_chart(history, t),
            use_container_width=True,
            config={"displayModeBar": False},
        )
    else:
        st.caption("📌 DB history builds up as the pipeline runs (every 10 min).")

# ── Tab 3: Technicals ─────────────────────────────────
with tab3:
    if not tech:
        st.info("Technicals unavailable. Update routes.py to the latest version.")
        st.stop()

    tc1, tc2 = st.columns([2, 3])

    with tc1:
        rsi_data = tech.get("rsi", {})
        rsi_val  = rsi_data.get("value")
        rsi_lbl  = rsi_data.get("label","N/A")
        if rsi_val is not None:
            st.plotly_chart(rsi_gauge(rsi_val, t), use_container_width=True,
                            config={"displayModeBar": False})
            st.markdown(
                f"<p style='text-align:center;color:{tm};font-size:0.78rem;"
                f"margin-top:-10px'>{rsi_lbl}</p>",
                unsafe_allow_html=True,
            )
        else:
            st.info("RSI unavailable (need ≥3 history points)")

    with tc2:
        st.markdown("<div class='section-header'>Support & Resistance</div>",
                    unsafe_allow_html=True)
        support    = tech.get("support")
        resistance = tech.get("resistance")
        pos_pct    = tech.get("price_position_pct") or 50
        cb         = t["card_border"]
        ab         = t["accent_blue"]
        card_bg    = t["card_bg"]

        if support and resistance:
            st.markdown(
                f"<div class='crypto-card'>"
                f"<div style='display:flex;justify-content:space-between;margin-bottom:0.5rem'>"
                f"<span style='color:{t['accent_red']};font-weight:600'>Support: ${support:,.4f}</span>"
                f"<span style='color:{t['accent_green']};font-weight:600'>Resistance: ${resistance:,.4f}</span>"
                f"</div>"
                f"<div style='position:relative;background:{cb};border-radius:6px;height:10px;margin:0.5rem 0'>"
                f"<div style='position:absolute;left:{pos_pct}%;transform:translateX(-50%);"
                f"top:-3px;width:16px;height:16px;border-radius:50%;"
                f"background:{ab};border:2px solid {card_bg}'></div>"
                f"</div>"
                f"<div style='text-align:center;color:{tm};font-size:0.78rem'>"
                f"Price at {pos_pct}% between support and resistance</div>"
                f"</div>",
                unsafe_allow_html=True,
            )

    st.divider()
    st.markdown("<div class='section-header'>Other Indicators</div>", unsafe_allow_html=True)
    ind1, ind2, ind3 = st.columns(3)

    trend      = tech.get("trend","—")
    intraday   = tech.get("intraday_position_pct")
    trend_color = (
        t["accent_green"] if "↑" in trend
        else t["accent_red"] if "↓" in trend
        else t["neutral"]
    )

    with ind1:
        st.markdown(
            f"<div class='crypto-card' style='text-align:center'>"
            f"<div style='color:{tm};font-size:0.72rem;text-transform:uppercase'>Short-term Trend</div>"
            f"<div style='color:{trend_color};font-weight:700;font-size:1.2rem;margin-top:4px'>{trend}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
    with ind2:
        if intraday is not None:
            st.markdown(
                f"<div class='crypto-card' style='text-align:center'>"
                f"<div style='color:{tm};font-size:0.72rem;text-transform:uppercase'>Intraday Position</div>"
                f"<div style='color:{tp};font-weight:700;font-size:1.2rem;margin-top:4px'>{intraday}%</div>"
                f"<div style='color:{tm};font-size:0.72rem'>of today's range</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
    with ind3:
        rsi_note = tech.get("rsi", {}).get("note","")
        if rsi_note:
            st.markdown(
                f"<div class='crypto-card'>"
                f"<div style='color:{tm};font-size:0.72rem;text-transform:uppercase'>RSI Note</div>"
                f"<div style='color:{ts};font-size:0.78rem;margin-top:4px'>{rsi_note}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )