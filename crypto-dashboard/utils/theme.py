# ============================================================
# utils/theme.py
# 4 themes: Dark / Light / Crypto Neon / System Default
# ============================================================

import streamlit as st

THEMES = {
    "🌑 Dark": {
        "bg":            "#0f1117",
        "card_bg":       "#1a1d27",
        "card_border":   "#2d3748",
        "text_primary":  "#e2e8f0",
        "text_secondary":"#94a3b8",
        "text_muted":    "#64748b",
        "accent_green":  "#22c55e",
        "accent_red":    "#ef4444",
        "accent_yellow": "#f59e0b",
        "accent_blue":   "#3b82f6",
        "accent_purple": "#8b5cf6",
        "positive":      "#22c55e",
        "negative":      "#ef4444",
        "neutral":       "#94a3b8",
        "chart_bg":      "#1a1d27",
        "chart_grid":    "#2d3748",
        "chart_line":    "#3b82f6",
        "sidebar_bg":    "#111827",
    },
    "☀️ Light": {
        "bg":            "#f8fafc",
        "card_bg":       "#ffffff",
        "card_border":   "#e2e8f0",
        "text_primary":  "#0f172a",
        "text_secondary":"#475569",
        "text_muted":    "#94a3b8",
        "accent_green":  "#16a34a",
        "accent_red":    "#dc2626",
        "accent_yellow": "#d97706",
        "accent_blue":   "#2563eb",
        "accent_purple": "#7c3aed",
        "positive":      "#16a34a",
        "negative":      "#dc2626",
        "neutral":       "#64748b",
        "chart_bg":      "#ffffff",
        "chart_grid":    "#f1f5f9",
        "chart_line":    "#2563eb",
        "sidebar_bg":    "#f1f5f9",
    },
    "💎 Crypto Neon": {
        "bg":            "#050a14",
        "card_bg":       "#0a1628",
        "card_border":   "#00d4ff33",
        "text_primary":  "#e0f7ff",
        "text_secondary":"#7dd3fc",
        "text_muted":    "#38bdf8",
        "accent_green":  "#00ff88",
        "accent_red":    "#ff3366",
        "accent_yellow": "#ffcc00",
        "accent_blue":   "#00d4ff",
        "accent_purple": "#bf5af2",
        "positive":      "#00ff88",
        "negative":      "#ff3366",
        "neutral":       "#7dd3fc",
        "chart_bg":      "#0a1628",
        "chart_grid":    "#0f2840",
        "chart_line":    "#00d4ff",
        "sidebar_bg":    "#060d1a",
    },
    "🖥️ System Default": {
        "bg":            "transparent",
        "card_bg":       "rgba(255,255,255,0.05)",
        "card_border":   "rgba(128,128,128,0.2)",
        "text_primary":  "inherit",
        "text_secondary":"inherit",
        "text_muted":    "rgba(128,128,128,0.8)",
        "accent_green":  "#22c55e",
        "accent_red":    "#ef4444",
        "accent_yellow": "#f59e0b",
        "accent_blue":   "#3b82f6",
        "accent_purple": "#8b5cf6",
        "positive":      "#22c55e",
        "negative":      "#ef4444",
        "neutral":       "#6b7280",
        "chart_bg":      "rgba(0,0,0,0)",
        "chart_grid":    "rgba(128,128,128,0.15)",
        "chart_line":    "#3b82f6",
        "sidebar_bg":    "transparent",
    },
}

DEFAULT_THEME = "🌑 Dark"


def get_theme(name: str) -> dict:
    return THEMES.get(name, THEMES[DEFAULT_THEME])


def inject_css(t: dict):
    is_system = t["bg"] == "transparent"
    st.markdown(f"""
    <style>
    /* Global background */
    .stApp {{
        {"" if is_system else f"background-color: {t['bg']} !important;"}
    }}
    /* Sidebar */
    section[data-testid="stSidebar"] {{
        {"" if is_system else f"background-color: {t['sidebar_bg']} !important;"}
    }}
    /* Hide Streamlit branding */
    MainMenu, footer {{ visibility: hidden; }}

    /* Metric */
    [data-testid="stMetricLabel"] p {{
        color: {t['text_secondary']} !important;
        font-size: 0.78rem !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }}
    [data-testid="stMetricValue"] {{
        color: {t['text_primary']} !important;
        font-size: 1.35rem !important;
        font-weight: 700 !important;
    }}

    /* Cards */
    .crypto-card {{
        background: {t['card_bg']};
        border: 1px solid {t['card_border']};
        border-radius: 12px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.6rem;
    }}

    /* Signal badges */
    .badge-buy  {{ background:{t['accent_green']}22; color:{t['accent_green']};
                   border:1px solid {t['accent_green']}66; border-radius:6px;
                   padding:2px 10px; font-size:0.78rem; font-weight:700; }}
    .badge-sell {{ background:{t['accent_red']}22; color:{t['accent_red']};
                   border:1px solid {t['accent_red']}66; border-radius:6px;
                   padding:2px 10px; font-size:0.78rem; font-weight:700; }}
    .badge-hold {{ background:{t['text_muted']}22; color:{t['text_muted']};
                   border:1px solid {t['text_muted']}55; border-radius:6px;
                   padding:2px 10px; font-size:0.78rem; font-weight:700; }}

    /* Price colors */
    .price-up   {{ color:{t['positive']} !important; font-weight:600; }}
    .price-down {{ color:{t['negative']} !important; font-weight:600; }}
    .price-flat {{ color:{t['neutral']}  !important; }}

    /* Section headers */
    .section-header {{
        color: {t['text_secondary']};
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        margin-bottom: 0.5rem;
        padding-bottom: 0.3rem;
        border-bottom: 1px solid {t['card_border']};
    }}

    /* Alert type colors */
    .alert-strong-bullish {{ color:{t['accent_green']}; font-weight:700; }}
    .alert-strong-bearish {{ color:{t['accent_red']}; font-weight:700; }}
    .alert-bearish        {{ color:{t['accent_yellow']}; font-weight:600; }}
    .alert-surge          {{ color:{t['accent_blue']}; font-weight:700; }}
    .alert-drop           {{ color:{t['accent_red']}; font-weight:600; }}

    /* Scrollbar */
    ::-webkit-scrollbar {{ width:5px; height:5px; }}
    ::-webkit-scrollbar-track {{ background:{t['bg']}; }}
    ::-webkit-scrollbar-thumb {{ background:{t['card_border']}; border-radius:10px; }}

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        gap:6px;
        border-radius:10px;
        padding:4px;
    }}
    .stTabs [data-baseweb="tab"] {{
        border-radius:8px;
        padding:6px 16px;
    }}
    </style>
    """, unsafe_allow_html=True)