# ============================================================
# pages/1_Market_Overview.py
# FIXED: f-string backslash (Python 3.11), rgba colors
# ============================================================

import streamlit as st
import pandas as pd
from utils.api import get_market_snapshot, get_analytics
from utils.charts import fng_gauge, market_breadth_bar, alert_donut
from utils.theme import get_theme, inject_css

st.set_page_config(page_title="Market Overview", page_icon="📊", layout="wide")

t = get_theme(st.session_state.get("theme", "🌑 Dark"))
inject_css(t)

tp = t["text_primary"]; tm = t["text_muted"]; ts = t["text_secondary"]
ab = t["accent_blue"];  cg = t["card_border"]; cb = t["card_bg"]

# ── Shared Sidebar ────────────────────────────────────
st.markdown(f"""<style>
[data-testid="stSidebarNav"] {{ display: none !important; }}
.nav-link {{
    display:flex;align-items:center;gap:10px;padding:8px 12px;
    border-radius:8px;text-decoration:none !important;
    color:{ts} !important;font-size:0.88rem;font-weight:500;
    transition:background 0.15s;margin-bottom:2px;
}}
.nav-link:hover {{ background:{cg};color:{tp} !important; }}
.nav-link.active {{
    background:{ab}20;border-left:3px solid {ab};
    color:{tp} !important;font-weight:700;padding-left:9px;
}}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown(
        f"<div style='text-align:center;padding:1.4rem 0 1rem'>"
        f"<div style='font-size:2.4rem'>🚀</div>"
        f"<div style='color:{tp};font-size:1.15rem;font-weight:800;margin-top:6px'>Crypto Alert</div>"
        f"<div style='color:{tm};font-size:0.7rem;margin-top:3px'>Powered by CoinGecko + AI</div>"
        f"</div>", unsafe_allow_html=True)
    st.markdown(f"<hr style='border:none;border-top:1px solid {cg};margin:0 0 0.4rem'>",
                unsafe_allow_html=True)
    for href, icon, label, active in [
        ("/",                "🏠", "Home",           False),
        ("/Market_Overview", "📊", "Market Overview", True),
        ("/Alerts",          "🚨", "Alerts",          False),
        ("/Coin_Explorer",   "🔍", "Coin Explorer",   False),
    ]:
        cls = "nav-link active" if active else "nav-link"
        st.markdown(f"<a href='{href}' target='_self' class='{cls}'>"
                    f"<span style='font-size:1rem'>{icon}</span><span>{label}</span></a>",
                    unsafe_allow_html=True)
    st.markdown(f"<hr style='border:none;border-top:1px solid {cg};margin:0.5rem 0'>",
                unsafe_allow_html=True)


# ── Helpers ──────────────────────────────────────────
def _color_change(val: str) -> str:
    try:
        v = float(val.replace("%", "").replace("+", ""))
        if v > 0:  return f'<span class="price-up">{val}</span>'
        if v < 0:  return f'<span class="price-down">{val}</span>'
    except Exception:
        pass
    return f'<span class="price-flat">{val}</span>'


def _badge(signal: str) -> str:
    s = signal.upper()
    if "BUY"  in s: return '<span class="badge-buy">BUY</span>'
    if "SELL" in s: return '<span class="badge-sell">SELL</span>'
    return '<span class="badge-hold">HOLD</span>'


def _fmt_mcap(v: float) -> str:
    if v >= 1e12: return f"${v/1e12:.2f}T"
    if v >= 1e9:  return f"${v/1e9:.2f}B"
    if v >= 1e6:  return f"${v/1e6:.2f}M"
    return f"${v:,.0f}"


# ── Sidebar ───────────────────────────────────────────
with st.sidebar:
    st.markdown("<div class='section-header'>Filters</div>", unsafe_allow_html=True)
    sentiment_filter = st.selectbox("Sentiment", ["All", "Bullish", "Neutral", "Bearish"])
    search_filter    = st.text_input("Search coin", placeholder="BTC, Bitcoin…")
    show_stables     = st.checkbox("Show stablecoins", value=False)
    st.divider()
    auto_refresh = st.checkbox("Auto-refresh every 60s", value=False)

# ── Fetch ─────────────────────────────────────────────
with st.spinner("Loading market data…"):
    data = get_market_snapshot(
        sentiment=sentiment_filter if sentiment_filter != "All" else None,
        search=search_filter or None,
    )

if "error" in data:
    st.error(f"❌ Backend unreachable: `{data['error']}`")
    st.info("Make sure FastAPI is running — `uvicorn main:app --port 8080`")
    st.stop()

coins        = data.get("coins", [])
fng          = data.get("fear_and_greed", {})
last_updated = data.get("last_updated", "—")
next_upd     = data.get("next_update_minutes", 10)

# ── Header ────────────────────────────────────────────
h1, h2 = st.columns([6, 1])
with h1:
    st.markdown(f"<h2 style='color:{t['text_primary']};margin:0'>📊 Market Overview</h2>",
                unsafe_allow_html=True)
    st.caption(f"Last updated: **{last_updated}** &nbsp;|&nbsp; Next update in **{next_upd} min**")
with h2:
    if st.button("🔄 Refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

st.divider()

# ── Row 1: F&G + Breadth + Quick Stats ───────────────
col_gauge, col_mid, col_stats = st.columns([2, 3, 3])

with col_gauge:
    if fng:
        st.plotly_chart(
            fng_gauge(fng.get("score", 50), fng.get("display", "Neutral 😐"), t),
            use_container_width=True, config={"displayModeBar": False}
        )
        st.markdown(
            f"<p style='color:{t['text_muted']};font-size:0.76rem;text-align:center;"
            f"margin-top:-8px'>{fng.get('interpretation','')}</p>",
            unsafe_allow_html=True,
        )
    else:
        st.info("F&G unavailable")

with col_mid:
    st.markdown("<div class='section-header'>Market Breadth</div>", unsafe_allow_html=True)
    if fng:
        st.plotly_chart(
            market_breadth_bar(
                fng.get("coins_up", 0),
                fng.get("coins_neutral", 0),
                fng.get("coins_down", 0),
                t,
            ),
            use_container_width=True, config={"displayModeBar": False}
        )
        bd = fng.get("breakdown", {})
        b1, b2 = st.columns(2)
        b1.metric("Price Momentum", f"{bd.get('momentum',0):.0f}/100")
        b1.metric("BTC Signal",     f"{bd.get('btc_signal',0):.0f}/100")
        b2.metric("Breadth",        f"{bd.get('breadth',0):.0f}/100")
        b2.metric("Stable Flight",  f"{bd.get('stable_flight',0):.0f}/100")

with col_stats:
    st.markdown("<div class='section-header'>Quick Stats</div>", unsafe_allow_html=True)
    non_s = [c for c in coins if not c.get("is_stable")]
    buys  = [c for c in non_s if "BUY"  in c.get("signal","")]
    sells = [c for c in non_s if "SELL" in c.get("signal","")]

    q1, q2 = st.columns(2)
    q1.metric("Total Coins",     len(coins))
    q1.metric("🟢 BUY signals",  len(buys))
    q2.metric("Non-Stable",      len(non_s))
    q2.metric("🔴 SELL signals", len(sells))

    if non_s:
        def _pct(c):
            try: return float(c["change_24h"].replace("%","").replace("+",""))
            except: return 0.0
        top_g = max(non_s, key=_pct, default=None)
        top_l = min(non_s, key=_pct, default=None)
        if top_g:
            st.markdown(
                f"<small style='color:{t['text_muted']}'>Top Gainer: "
                f"<b style='color:{t['accent_green']}'>"
                f"{top_g['symbol']} {top_g['change_24h']}</b></small>",
                unsafe_allow_html=True)
        if top_l:
            st.markdown(
                f"<small style='color:{t['text_muted']}'>Top Loser: "
                f"<b style='color:{t['accent_red']}'>"
                f"{top_l['symbol']} {top_l['change_24h']}</b></small>",
                unsafe_allow_html=True)

st.divider()

# ── Row 2: Coin Table ─────────────────────────────────
display = coins if show_stables else [c for c in coins if not c.get("is_stable")]
st.markdown(
    f"<div class='section-header'>Coins ({len(display)})</div>",
    unsafe_allow_html=True,
)

if not display:
    st.info("No coins match the current filters.")
else:
    # FIX: pre-compute all variables outside f-string to avoid backslash issue
    card_bg     = t["card_bg"]
    card_border = t["card_border"]
    sidebar_bg  = t["sidebar_bg"]
    text_muted  = t["text_muted"]
    text_primary= t["text_primary"]
    text_sec    = t["text_secondary"]
    green       = t["accent_green"]
    red         = t["accent_red"]

    TH = "padding:9px 8px;text-align:left;font-size:0.72rem;text-transform:uppercase;letter-spacing:0.07em"
    headers = ["#", "Coin", "Price", "24h %", "Mkt Cap", "Score", "Signal"]
    th_html = "".join(
        f"<th style='{TH};color:{text_muted}'>{h}</th>"
        for h in headers
    )

    rows = ""
    for c in display:
        price  = c.get("price", 0)
        pfmt   = f"${price:,.4f}" if price < 10 else f"${price:,.2f}"
        score  = c.get("score", 0)
        bar_w  = int(abs(score) * 100)
        bar_c  = green if score >= 0 else red
        stable_tag = (
            f" <small style='color:{text_muted}'>stable</small>"
            if c.get("is_stable") else ""
        )

        rows += (
            f"<tr style='border-bottom:1px solid {card_border}'>"
            f"<td style='padding:9px 8px;color:{text_muted};font-size:0.8rem'>{c.get('rank','—')}</td>"
            f"<td style='padding:9px 8px'>"
            f"<span style='color:{text_primary};font-weight:600'>{c.get('name','—')}</span>"
            f"<span style='color:{text_muted};font-size:0.76rem;margin-left:5px'>{c.get('symbol','')}{stable_tag}</span>"
            f"</td>"
            f"<td style='padding:9px 8px;color:{text_primary};font-weight:600'>{pfmt}</td>"
            f"<td style='padding:9px 8px'>{_color_change(c.get('change_24h','0%'))}</td>"
            f"<td style='padding:9px 8px;color:{text_sec};font-size:0.83rem'>{_fmt_mcap(c.get('market_cap',0))}</td>"
            f"<td style='padding:9px 8px;min-width:110px'>"
            f"<span style='color:{text_sec};font-size:0.8rem'>{score:+.3f}</span>"
            f"<div style='width:100%;background:{card_border};border-radius:4px;height:5px;margin-top:3px'>"
            f"<div style='width:{bar_w}%;max-width:100%;background:{bar_c};border-radius:4px;height:5px'></div>"
            f"</div></td>"
            f"<td style='padding:9px 8px'>{_badge(c.get('signal','HOLD'))}</td>"
            f"</tr>"
        )

    table_html = (
        f"<table style='width:100%;border-collapse:collapse;background:{card_bg};"
        f"border-radius:12px;overflow:hidden;border:1px solid {card_border}'>"
        f"<thead><tr style='background:{sidebar_bg}'>{th_html}</tr></thead>"
        f"<tbody>{rows}</tbody></table>"
    )
    st.markdown(table_html, unsafe_allow_html=True)

# ── System Status (collapsible) ───────────────────────
st.divider()
with st.expander("⚙️ System Status", expanded=False):
    analytics = get_analytics()
    if "error" in analytics:
        st.warning(f"Analytics unavailable: {analytics['error']}")
    else:
        ov = analytics.get("overview", {})
        sc = analytics.get("scores", {})
        ab = analytics.get("alert_breakdown", {})
        ph = analytics.get("pipeline_history", [])

        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Coins Tracked",  ov.get("unique_coins", "—"))
        a2.metric("Total Alerts",   ov.get("total_alerts", "—"))
        a3.metric("Avg Score",      f"{sc.get('avg_score', 0):+.4f}")
        a4.metric("Avg Confidence", f"{sc.get('avg_confidence', 0):.4f}")

        ac1, ac2 = st.columns([2, 3])
        with ac1:
            if ab:
                st.plotly_chart(alert_donut(ab, t), use_container_width=True,
                                config={"displayModeBar": False})
        with ac2:
            if ph:
                df_ph = pd.DataFrame(ph)
                df_ph["✓"] = df_ph["status"].map(
                    {"success": "✅", "failed": "❌"}).fillna("🟡")
                st.dataframe(
                    df_ph[["run","✓","coins_fetched","alerts_fired","duration_sec","started_at"]
                          ].rename(columns={"run":"Run","coins_fetched":"Coins",
                                            "alerts_fired":"Alerts","duration_sec":"Dur(s)",
                                            "started_at":"Started"}),
                    use_container_width=True, hide_index=True,
                )

# Auto-refresh
if auto_refresh:
    import time; time.sleep(60)
    st.cache_data.clear()
    st.rerun()