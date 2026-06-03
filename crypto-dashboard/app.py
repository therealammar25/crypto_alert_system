# ============================================================
# app.py  —  Home Dashboard
# ============================================================

import streamlit as st
from utils.theme import THEMES, DEFAULT_THEME, get_theme, inject_css

st.set_page_config(
    page_title="Crypto Alert System",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "theme" not in st.session_state:
    st.session_state["theme"] = DEFAULT_THEME
if "api_base_url" not in st.session_state:
    st.session_state["api_base_url"] = "http://127.0.0.1:8080/api/v1"

t = get_theme(st.session_state["theme"])
inject_css(t)

tp = t["text_primary"]
tm = t["text_muted"]
ts = t["text_secondary"]
ab = t["accent_blue"]
cg = t["card_border"]
cb = t["card_bg"]
ag = t["accent_green"]
ap = t["accent_purple"]
ay = t["accent_yellow"]

# ══════════════════════════════════════════════════════
# CSS
# ══════════════════════════════════════════════════════
st.markdown(f"""
<style>
[data-testid="stSidebarNav"] {{ display: none !important; }}

.nav-link {{
    display: flex; align-items: center; gap: 10px;
    padding: 8px 12px; border-radius: 8px;
    text-decoration: none !important;
    color: {ts} !important; font-size: 0.88rem; font-weight: 500;
    transition: background 0.15s; margin-bottom: 2px;
}}
.nav-link:hover {{ background: {cg}; color: {tp} !important; }}
.nav-link.active {{
    background: {ab}20; border-left: 3px solid {ab};
    color: {tp} !important; font-weight: 700; padding-left: 9px;
}}

/* Fully clickable card */
a.page-card {{
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    text-align: center;
    text-decoration: none !important;
    background: {cb};
    border: 1px solid {cg};
    border-radius: 14px;
    padding: 2.2rem 1.5rem;
    height: 210px;
    box-sizing: border-box;
    cursor: pointer;
    transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
    width: 100%;
}}
a.page-card:hover {{
    border-color: {ab} !important;
    box-shadow: 0 6px 24px rgba(59,130,246,0.18);
    transform: translateY(-3px);
}}
a.page-card .c-icon  {{ font-size: 2.3rem; line-height: 1; }}
a.page-card .c-title {{ color: {tp}; font-weight: 700; font-size: 1.02rem; }}
a.page-card .c-desc  {{ color: {ts}; font-size: 0.82rem; line-height: 1.4; }}
a.page-card .c-cta   {{ color: {ab}; font-size: 0.82rem; font-weight: 600; margin-top: 4px; }}

/* Equal columns */
[data-testid="stHorizontalBlock"] > div {{
    flex: 1 1 0% !important; min-width: 0 !important;
}}
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════
# Sidebar
# ══════════════════════════════════════════════════════
with st.sidebar:
    st.markdown(
        f"<div style='text-align:center;padding:1.4rem 0 1rem'>"
        f"<div style='font-size:2.4rem'>🚀</div>"
        f"<div style='color:{tp};font-size:1.15rem;font-weight:800;margin-top:6px'>"
        f"Crypto Alert</div>"
        f"<div style='color:{tm};font-size:0.7rem;margin-top:3px'>"
        f"Powered by CoinGecko + AI</div>"
        f"</div>",
        unsafe_allow_html=True,
    )
    st.markdown(f"<hr style='border:none;border-top:1px solid {cg};margin:0 0 0.4rem'>",
                unsafe_allow_html=True)

    for href, icon, label, active in [
        ("/",                "🏠", "Home",           True),
        ("/Market_Overview", "📊", "Market Overview", False),
        ("/Alerts",          "🚨", "Alerts",          False),
        ("/Coin_Explorer",   "🔍", "Coin Explorer",   False),
    ]:
        cls = "nav-link active" if active else "nav-link"
        st.markdown(
            f"<a href='{href}' target='_self' class='{cls}'>"
            f"<span style='font-size:1rem'>{icon}</span><span>{label}</span></a>",
            unsafe_allow_html=True,
        )

    st.markdown(f"<hr style='border:none;border-top:1px solid {cg};margin:0.5rem 0'>",
                unsafe_allow_html=True)

    st.markdown(f"<p style='color:{tm};font-size:0.68rem;font-weight:700;"
                f"text-transform:uppercase;letter-spacing:0.1em;margin:0 0 4px 2px'>"
                f"Appearance</p>", unsafe_allow_html=True)
    chosen = st.selectbox("Theme", list(THEMES.keys()),
                          index=list(THEMES.keys()).index(st.session_state["theme"]),
                          key="theme_selector", label_visibility="collapsed")
    if chosen != st.session_state["theme"]:
        st.session_state["theme"] = chosen
        st.rerun()

    st.markdown(f"<p style='color:{tm};font-size:0.68rem;font-weight:700;"
                f"text-transform:uppercase;letter-spacing:0.1em;margin:0.5rem 0 4px 2px'>"
                f"Backend URL</p>", unsafe_allow_html=True)
    new_url = st.text_input("API", value=st.session_state["api_base_url"],
                            label_visibility="collapsed")
    if new_url != st.session_state["api_base_url"]:
        st.session_state["api_base_url"] = new_url
        st.cache_data.clear()
        st.rerun()

# ══════════════════════════════════════════════════════
# Hero
# ══════════════════════════════════════════════════════
st.markdown(
    f"<div style='text-align:center;padding:2rem 1rem 1.5rem'>"
    f"<div style='font-size:3rem'>🚀</div>"
    f"<h1 style='color:{tp};margin:0.3rem 0 0.2rem;font-size:2rem;font-weight:800'>"
    f"Crypto Alert System</h1>"
    f"<p style='color:{ts};font-size:0.92rem;margin:0'>"
    f"Real-time monitoring &nbsp;·&nbsp; AI-powered signals &nbsp;·&nbsp; Smart alerts</p>"
    f"</div>",
    unsafe_allow_html=True,
)

# ══════════════════════════════════════════════════════
# Cards — pure HTML <a> tags, fully clickable
# ══════════════════════════════════════════════════════
cards_html = f"""
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:1.2rem;margin-top:0.5rem">

  <a href="/Market_Overview" target="_self" class="page-card">
    <span class="c-icon">📊</span>
    <span class="c-title">Market Overview</span>
    <span class="c-desc">Live coin prices, Fear &amp; Greed Index, market breadth</span>
    <span class="c-cta">Open →</span>
  </a>

  <a href="/Alerts" target="_self" class="page-card">
    <span class="c-icon">🚨</span>
    <span class="c-title">Alerts</span>
    <span class="c-desc">AI-generated buy/sell alerts with confidence scores</span>
    <span class="c-cta">Open →</span>
  </a>

  <a href="/Coin_Explorer" target="_self" class="page-card">
    <span class="c-icon">🔍</span>
    <span class="c-title">Coin Explorer</span>
    <span class="c-desc">Search any coin — AI analysis, technicals, charts</span>
    <span class="c-cta">Open →</span>
  </a>

</div>
"""
st.markdown(cards_html, unsafe_allow_html=True)

# ── Footer ────────────────────────────────────────────
st.markdown(
    f"<div style='display:flex;justify-content:center;gap:3.5rem;"
    f"margin-top:2.2rem;padding-top:1.5rem;border-top:1px solid {cg}'>"
    f"<div style='text-align:center'><div style='color:{ag};font-size:1.2rem;font-weight:800'>"
    f"Live</div><div style='color:{tm};font-size:0.72rem'>Data Feed</div></div>"
    f"<div style='text-align:center'><div style='color:{ab};font-size:1.2rem;font-weight:800'>"
    f"AI</div><div style='color:{tm};font-size:0.72rem'>Powered Signals</div></div>"
    f"<div style='text-align:center'><div style='color:{ap};font-size:1.2rem;font-weight:800'>"
    f"4</div><div style='color:{tm};font-size:0.72rem'>Themes</div></div>"
    f"<div style='text-align:center'><div style='color:{ay};font-size:1.2rem;font-weight:800'>"
    f"10m</div><div style='color:{tm};font-size:0.72rem'>Auto Refresh</div></div>"
    f"</div>",
    unsafe_allow_html=True,
)