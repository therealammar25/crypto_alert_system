# ============================================================
# pages/2_Alerts.py
# FIXED: confidence field — safe float conversion (was "HIGH"/"MEDIUM" string)
# ============================================================

import streamlit as st
import pandas as pd
from utils.api import get_alerts
from utils.theme import get_theme, inject_css

st.set_page_config(page_title="Alerts", page_icon="🚨", layout="wide")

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
        ("/Alerts",          "🚨", "Alerts",          True),
        ("/Coin_Explorer",   "🔍", "Coin Explorer",   False),
    ]:
        _cls = "nav-link active" if _active else "nav-link"
        st.markdown(f"<a href='{_href}' target='_self' class='{_cls}'>"
                    f"<span style='font-size:1rem'>{_icon}</span><span>{_label}</span></a>",
                    unsafe_allow_html=True)
    st.markdown(f"<hr style='border:none;border-top:1px solid {cg_s};margin:0.5rem 0'>",
                unsafe_allow_html=True)


ALERT_STYLES = {
    "STRONG_BULLISH": {"icon": "🚀", "color": "#22c55e", "label": "Strong Bullish"},
    "PRICE_SURGE":    {"icon": "⚡", "color": "#3b82f6", "label": "Price Surge"},
    "STRONG_BEARISH": {"icon": "🔻", "color": "#ef4444", "label": "Strong Bearish"},
    "BEARISH":        {"icon": "⚠️", "color": "#f59e0b", "label": "Bearish"},
    "PRICE_DROP":     {"icon": "📉", "color": "#f97316", "label": "Price Drop"},
    "DEPEG":          {"icon": "🔗", "color": "#8b5cf6", "label": "Stablecoin Depeg"},
}

# FIX: confidence can be float (0.85) OR string ("HIGH"/"MEDIUM"/"LOW")
# Map both to 0-100 int safely
def _conf_to_pct(raw) -> int:
    if isinstance(raw, (int, float)):
        try:
            v = float(raw)
            # if already 0-1 range
            if 0.0 <= v <= 1.0:
                return int(v * 100)
            # if already 0-100 range
            return int(min(v, 100))
        except Exception:
            return 0
    if isinstance(raw, str):
        mapping = {"HIGH": 85, "MEDIUM": 55, "LOW": 25,
                   "VERY HIGH": 95, "VERY LOW": 10}
        return mapping.get(raw.strip().upper(), 50)
    return 0


# ── Sidebar ───────────────────────────────────────────
with st.sidebar:
    st.markdown("<div class='section-header'>Filters</div>", unsafe_allow_html=True)
    limit       = st.slider("Max alerts", 10, 200, 50, step=10)
    latest_only = st.checkbox("Latest pipeline run only", value=False)
    type_filter = st.multiselect(
        "Alert types",
        options=list(ALERT_STYLES.keys()),
        default=[],
        placeholder="All types",
    )
    st.divider()
    auto_refresh = st.checkbox("Auto-refresh every 30s", value=False)

# ── Fetch ─────────────────────────────────────────────
with st.spinner("Loading alerts…"):
    data = get_alerts(limit=limit, latest_run_only=latest_only)

if "error" in data:
    st.error(f"❌ Backend unreachable: `{data['error']}`")
    st.stop()

alerts = data.get("alerts", [])
if type_filter:
    alerts = [a for a in alerts if a.get("alert_type","") in type_filter]

# ── Header ────────────────────────────────────────────
h1, h2 = st.columns([6, 1])
with h1:
    st.markdown(f"<h2 style='color:{t['text_primary']};margin:0'>🚨 Alerts</h2>",
                unsafe_allow_html=True)
    st.caption(f"Showing **{len(alerts)}** alert(s)")
with h2:
    if st.button("🔄 Refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

st.divider()

if not alerts:
    st.info("No alerts found. Pipeline may not have run yet or no signals crossed thresholds.")
    st.stop()

# ── Summary row ───────────────────────────────────────
type_counts = {}
for a in alerts:
    at = a.get("alert_type", "UNKNOWN")
    type_counts[at] = type_counts.get(at, 0) + 1

cols = st.columns(min(len(type_counts), 5))
for col, (atype, cnt) in zip(cols, type_counts.items()):
    style = ALERT_STYLES.get(atype, {"icon":"❓","color":t["accent_purple"],"label":atype})
    with col:
        st.markdown(
            f"<div class='crypto-card' style='text-align:center;padding:0.7rem'>"
            f"<div style='font-size:1.5rem'>{style['icon']}</div>"
            f"<div style='color:{style['color']};font-weight:700;font-size:1.1rem'>{cnt}</div>"
            f"<div style='color:{t['text_muted']};font-size:0.72rem'>{style['label']}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

st.divider()
st.markdown("<div class='section-header'>Alert Feed</div>", unsafe_allow_html=True)

for a in alerts:
    atype    = a.get("alert_type", "UNKNOWN")
    style    = ALERT_STYLES.get(atype, {"icon":"❓","color":t["accent_purple"],"label":atype})
    coin     = a.get("symbol", "—").upper()
    name     = a.get("coin", "—")
    msg      = a.get("reason", "")
    conf_raw = a.get("confidence", 0)
    score    = a.get("score", 0)
    price    = a.get("price", 0)
    change_raw = a.get("price_change", "0%") or "0%"
    # price_change comes as string "+1.5%" from API — parse safely
    try:
        change = float(str(change_raw).replace("%","").replace("+",""))
    except Exception:
        change = 0.0
    change_raw_str = change_raw if change_raw != "N/A" else "0%"
    ts       = a.get("created_at", "")

    # FIXED: safe conversion regardless of type
    conf_pct   = _conf_to_pct(conf_raw)
    change_cl  = "price-up" if change >= 0 else "price-down"
    price_fmt  = f"${price:,.4f}" if price < 10 else f"${price:,.2f}"
    change_fmt = f"{change:+.2f}%"

    if   conf_pct >= 70: bar_color = t["accent_green"]
    elif conf_pct >= 40: bar_color = t["accent_yellow"]
    else:                bar_color = t["accent_red"]

    # Pre-compute to avoid backslash in f-string
    icon        = style["icon"]
    slabel      = style["label"]
    scolor      = style["color"]
    text_muted  = t["text_muted"]
    text_primary= t["text_primary"]
    text_sec    = t["text_secondary"]
    card_bg     = t["card_bg"]
    card_border = t["card_border"]
    ts_display  = ts[:19] if ts else ""

    try:
        score_fmt = f"{float(score):+.4f}"
    except Exception:
        score_fmt = str(score)

    st.markdown(
        f"<div class='crypto-card' style='border-left:4px solid {scolor}'>"
        f"<div style='display:flex;justify-content:space-between;align-items:flex-start'>"
        f"<div>"
        f"<span style='font-size:1.2rem'>{icon}</span>"
        f"<span style='color:{scolor};font-weight:700;font-size:0.95rem;margin-left:6px'>{slabel}</span>"
        f"<span style='color:{text_muted};font-size:0.78rem;margin-left:8px'>{ts_display}</span>"
        f"</div>"
        f"<div style='text-align:right'>"
        f"<span style='color:{text_primary};font-weight:700'>{name}</span>"
        f"<span style='color:{text_muted};font-size:0.8rem;margin-left:5px'>({coin})</span>"
        f"</div></div>"
        f"<div style='margin-top:0.6rem;color:{text_sec};font-size:0.88rem'>{msg}</div>"
        f"<div style='display:flex;gap:2rem;margin-top:0.7rem;flex-wrap:wrap'>"
        f"<div><span style='color:{text_muted};font-size:0.72rem;text-transform:uppercase'>Price</span><br>"
        f"<span style='color:{text_primary};font-weight:600'>{price_fmt}</span></div>"
        f"<div><span style='color:{text_muted};font-size:0.72rem;text-transform:uppercase'>24h Change</span><br>"
        f"<span class='{change_cl}'>{change_fmt}</span></div>"
        f"<div><span style='color:{text_muted};font-size:0.72rem;text-transform:uppercase'>AI Score</span><br>"
        f"<span style='color:{text_sec};font-weight:600'>{score_fmt}</span></div>"
        f"<div style='flex:1;min-width:120px'>"
        f"<span style='color:{text_muted};font-size:0.72rem;text-transform:uppercase'>Confidence {conf_pct}%</span><br>"
        f"<div style='width:100%;background:{card_border};border-radius:4px;height:6px;margin-top:5px'>"
        f"<div style='width:{conf_pct}%;background:{bar_color};border-radius:4px;height:6px'></div>"
        f"</div></div></div></div>",
        unsafe_allow_html=True,
    )

if auto_refresh:
    import time; time.sleep(30)
    st.cache_data.clear()
    st.rerun()