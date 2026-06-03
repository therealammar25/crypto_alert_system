# ============================================================
# utils/charts.py
# Reusable Plotly chart builders
# FIXED: rgba() instead of 8-digit hex (Plotly 6.x incompatible)
# ============================================================

import plotly.graph_objects as go
import pandas as pd
from typing import List, Dict


def _hex_rgba(hex_color: str, alpha: float) -> str:
    """Convert #rrggbb + alpha float → rgba(r,g,b,alpha) for Plotly 6.x"""
    h = hex_color.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


# ══════════════════════════════════════════════════════
# Fear & Greed Gauge
# ══════════════════════════════════════════════════════
def fng_gauge(score: int, label: str, t: dict) -> go.Figure:
    if   score <= 20: color = t["accent_red"]
    elif score <= 40: color = "#f97316"
    elif score <= 59: color = t["accent_yellow"]
    elif score <= 79: color = "#84cc16"
    else:             color = t["accent_green"]

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": label, "font": {"size": 16, "color": t["text_secondary"]}},
        gauge={
            "axis": {
                "range": [0, 100],
                "tickwidth": 1,
                "tickcolor": t["text_muted"],
                "tickfont": {"color": t["text_muted"], "size": 10},
            },
            "bar": {"color": color, "thickness": 0.28},
            "bgcolor": t["card_bg"],
            "borderwidth": 0,
            "steps": [
                {"range": [0,  20], "color": _hex_rgba(t["accent_red"],    0.16)},
                {"range": [20, 40], "color": _hex_rgba("#f97316",          0.16)},
                {"range": [40, 60], "color": _hex_rgba(t["accent_yellow"], 0.16)},
                {"range": [60, 80], "color": _hex_rgba("#84cc16",          0.16)},
                {"range": [80,100], "color": _hex_rgba(t["accent_green"],  0.16)},
            ],
            "threshold": {
                "line": {"color": color, "width": 3},
                "thickness": 0.8,
                "value": score,
            },
        },
        number={"font": {"color": color, "size": 42}},
    ))
    fig.update_layout(
        height=220,
        margin=dict(l=20, r=20, t=45, b=10),
        paper_bgcolor=t["card_bg"],
        plot_bgcolor=t["card_bg"],
        font_color=t["text_primary"],
    )
    return fig


# ══════════════════════════════════════════════════════
# Market Breadth — stacked bar
# ══════════════════════════════════════════════════════
def market_breadth_bar(up: int, neutral: int, down: int, t: dict) -> go.Figure:
    total = up + neutral + down
    if total == 0:
        return _empty_fig("No data", t)

    fig = go.Figure()
    for val, name, color in [
        (up,      "Bullish", t["accent_green"]),
        (neutral, "Neutral", t["text_muted"]),
        (down,    "Bearish", t["accent_red"]),
    ]:
        pct = f"{val/total*100:.0f}%"
        fig.add_trace(go.Bar(
            x=[val], y=["Market"],
            orientation="h",
            name=name,
            marker_color=color,
            text=f"{val} ({pct})",
            textposition="inside",
            insidetextanchor="middle",
            hovertemplate=f"<b>{name}</b>: {val} coins ({pct})<extra></extra>",
        ))

    fig.update_layout(
        barmode="stack",
        height=58,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom", y=1.05,
            font=dict(color=t["text_secondary"], size=11),
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    return fig


# ══════════════════════════════════════════════════════
# Price History Line Chart
# ══════════════════════════════════════════════════════
def price_history_chart(history: List[Dict], coin_name: str, t: dict) -> go.Figure:
    if not history:
        return _empty_fig("No history data", t)

    df = pd.DataFrame(history)
    df["recorded_at"] = pd.to_datetime(df["recorded_at"])
    df = df.sort_values("recorded_at")

    fig = go.Figure()

    # Price area line — use rgba() for fillcolor
    fig.add_trace(go.Scatter(
        x=df["recorded_at"], y=df["price"],
        mode="lines",
        name="Price",
        line=dict(color=t["chart_line"], width=2),
        fill="tozeroy",
        fillcolor=_hex_rgba(t["chart_line"], 0.09),
        hovertemplate="<b>$%{y:,.4f}</b><br>%{x|%b %d %H:%M}<extra></extra>",
    ))

    # BUY markers
    buys = df[df["signal"].str.upper().str.contains("BUY", na=False)]
    if not buys.empty:
        fig.add_trace(go.Scatter(
            x=buys["recorded_at"], y=buys["price"],
            mode="markers", name="BUY",
            marker=dict(color=t["accent_green"], size=10, symbol="triangle-up"),
            hovertemplate="<b>BUY</b> — $%{y:,.4f}<extra></extra>",
        ))

    # SELL markers
    sells = df[df["signal"].str.upper().str.contains("SELL", na=False)]
    if not sells.empty:
        fig.add_trace(go.Scatter(
            x=sells["recorded_at"], y=sells["price"],
            mode="markers", name="SELL",
            marker=dict(color=t["accent_red"], size=10, symbol="triangle-down"),
            hovertemplate="<b>SELL</b> — $%{y:,.4f}<extra></extra>",
        ))

    fig.update_layout(**_base_layout(t, f"{coin_name} — Price History"))
    fig.update_yaxes(tickprefix="$")
    return fig


# ══════════════════════════════════════════════════════
# AI Score Trend
# ══════════════════════════════════════════════════════
def score_history_chart(history: List[Dict], t: dict) -> go.Figure:
    if not history:
        return _empty_fig("No history data", t)

    df = pd.DataFrame(history)
    df["recorded_at"] = pd.to_datetime(df["recorded_at"])
    df = df.sort_values("recorded_at")

    marker_colors = [
        t["accent_green"] if s >= 0.18 else
        t["accent_red"]   if s <= -0.18 else
        t["neutral"]
        for s in df["score"]
    ]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["recorded_at"], y=df["score"],
        mode="lines+markers",
        name="AI Score",
        line=dict(color=t["accent_purple"], width=2),
        marker=dict(color=marker_colors, size=7),
        hovertemplate="<b>Score: %{y:.4f}</b><br>%{x|%b %d %H:%M}<extra></extra>",
    ))

    for val, color, label in [
        ( 0.18, t["accent_green"], "BUY threshold"),
        (-0.18, t["accent_red"],   "SELL threshold"),
        ( 0.0,  t["text_muted"],   "Zero"),
    ]:
        fig.add_hline(
            y=val, line_dash="dash",
            line_color=color, opacity=0.5,
            annotation_text=label,
            annotation_font_color=color,
            annotation_font_size=10,
        )

    fig.update_layout(**_base_layout(t, "AI Score Trend"))
    fig.update_yaxes(range=[-1.1, 1.1])
    return fig


# ══════════════════════════════════════════════════════
# Sparkline (mini 7d)
# ══════════════════════════════════════════════════════
def sparkline_chart(prices: List[float], t: dict) -> go.Figure:
    if not prices or len(prices) < 2:
        return _empty_fig("No data", t)

    color = t["accent_green"] if prices[-1] >= prices[0] else t["accent_red"]
    fig = go.Figure(go.Scatter(
        y=prices, mode="lines",
        line=dict(color=color, width=2),
        fill="tozeroy",
        fillcolor=_hex_rgba(color, 0.13),
        hovertemplate="$%{y:,.4f}<extra></extra>",
    ))
    fig.update_layout(
        height=90,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        showlegend=False,
    )
    return fig


# ══════════════════════════════════════════════════════
# Alert Breakdown Donut
# ══════════════════════════════════════════════════════
def alert_donut(breakdown: dict, t: dict) -> go.Figure:
    if not breakdown:
        return _empty_fig("No alert data", t)

    color_map = {
        "STRONG_BULLISH": t["accent_green"],
        "PRICE_SURGE":    t["accent_blue"],
        "STRONG_BEARISH": t["accent_red"],
        "BEARISH":        t["accent_yellow"],
        "PRICE_DROP":     "#f97316",
    }
    labels = list(breakdown.keys())
    values = list(breakdown.values())
    colors = [color_map.get(l, t["accent_purple"]) for l in labels]

    fig = go.Figure(go.Pie(
        labels=labels, values=values,
        hole=0.58,
        marker=dict(colors=colors, line=dict(color=t["card_bg"], width=2)),
        textinfo="label+percent",
        textfont=dict(color=t["text_primary"], size=11),
        hovertemplate="<b>%{label}</b>: %{value}<extra></extra>",
    ))
    fig.update_layout(
        height=240,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor=t["card_bg"],
        showlegend=False,
        font_color=t["text_primary"],
    )
    return fig


# ══════════════════════════════════════════════════════
# RSI Gauge
# ══════════════════════════════════════════════════════
def rsi_gauge(rsi_val: float, t: dict) -> go.Figure:
    if   rsi_val >= 70: color = t["accent_red"]
    elif rsi_val <= 30: color = t["accent_green"]
    else:               color = t["accent_yellow"]

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=rsi_val,
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": "RSI", "font": {"size": 13, "color": t["text_secondary"]}},
        gauge={
            "axis": {"range": [0, 100], "tickfont": {"size": 9, "color": t["text_muted"]}},
            "bar": {"color": color, "thickness": 0.3},
            "bgcolor": t["card_bg"],
            "borderwidth": 0,
            "steps": [
                {"range": [0,  30], "color": _hex_rgba(t["accent_green"],  0.16)},
                {"range": [30, 70], "color": _hex_rgba(t["accent_yellow"], 0.10)},
                {"range": [70,100], "color": _hex_rgba(t["accent_red"],    0.16)},
            ],
            "threshold": {
                "line": {"color": color, "width": 3},
                "thickness": 0.8,
                "value": rsi_val,
            },
        },
        number={"font": {"color": color, "size": 30}},
    ))
    fig.update_layout(
        height=180,
        margin=dict(l=10, r=10, t=35, b=5),
        paper_bgcolor=t["card_bg"],
        font_color=t["text_primary"],
    )
    return fig


# ══════════════════════════════════════════════════════
# Helpers
# ══════════════════════════════════════════════════════
def _base_layout(t: dict, title: str) -> dict:
    return dict(
        title=dict(text=title, font=dict(color=t["text_secondary"], size=13)),
        paper_bgcolor=t["card_bg"],
        plot_bgcolor=t["chart_bg"],
        font_color=t["text_primary"],
        height=300,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis=dict(gridcolor=t["chart_grid"], color=t["text_muted"], showgrid=True),
        yaxis=dict(gridcolor=t["chart_grid"], color=t["text_muted"], showgrid=True),
        legend=dict(font=dict(color=t["text_secondary"], size=11), bgcolor="rgba(0,0,0,0)"),
        hovermode="x unified",
    )


def _empty_fig(msg: str, t: dict) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=msg, xref="paper", yref="paper",
        x=0.5, y=0.5, showarrow=False,
        font=dict(color=t["text_muted"], size=13),
    )
    fig.update_layout(
        paper_bgcolor=t["card_bg"],
        plot_bgcolor=t["chart_bg"],
        height=180,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
    )
    return fig