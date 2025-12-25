import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data import realtime_data_pipeline
from utils.frontend_utils import (
    compute_kpis,
    load_market_snapshot,
    portfolio_projection,
    recommend_action,
    risk_statistics,
    strategy_signal_table,
)

st.set_page_config(
    page_title="StraddleAI Dashboard",
    layout="wide",
    page_icon="📈",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .metric-card {background: linear-gradient(135deg, #0b1225 0%, #111a33 100%); padding: 18px 16px; border-radius: 14px; border: 1px solid #1f2a48;}
    .metric-value {font-size: 28px; font-weight: 700; color: #e6f1ff;}
    .metric-label {font-size: 13px; color: #94a3b8; letter-spacing: 0.05em; text-transform: uppercase;}
    .section-title {font-size: 22px; color: #e2e8f0; font-weight: 700; margin-top: 0px;}
    .signal-chip {padding: 6px 10px; border-radius: 12px; border: 1px solid #1f2a48; background: #0d152a; color: #cbd5e1; display: inline-block; margin: 4px 6px 4px 0;}
    .highlight {color: #6ee7b7;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_data(source: str, api_key: str, symbol: str) -> pd.DataFrame:
    if source == "Alpha Vantage (live pull)" and api_key and symbol:
        live_df = realtime_data_pipeline.run_realtime_data_pipeline(api_key=api_key, symbol=symbol.upper())
        live_df = live_df.ffill().bfill()
        return live_df.tail(300)
    return load_market_snapshot()


def price_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df.index, y=df["close"], mode="lines", name="Close", line=dict(color="#7dd3fc", width=3)))
    if {"BB_Upper", "BB_Lower"}.issubset(df.columns):
        fig.add_trace(go.Scatter(x=df.index, y=df["BB_Upper"], name="Upper Band", line=dict(color="#22d3ee", width=1, dash="dot")))
        fig.add_trace(go.Scatter(x=df.index, y=df["BB_Lower"], name="Lower Band", fill="tonexty", line=dict(color="#22d3ee", width=1, dash="dot"), fillcolor="rgba(34,211,238,0.08)"))
    fig.update_layout(
        height=380,
        margin=dict(l=10, r=10, t=30, b=10),
        template="plotly_dark",
        paper_bgcolor="#0b1225",
        plot_bgcolor="#0b1225",
        legend=dict(orientation="h", y=1.1, font=dict(size=12)),
        yaxis_title="Price",
    )
    return fig


def rsi_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df.index, y=df["RSI_14"], mode="lines", name="RSI 14", line=dict(color="#c084fc", width=2)))
    fig.add_hrect(y0=30, y1=70, fillcolor="rgba(255,255,255,0.04)", line_width=0)
    fig.update_layout(
        height=250,
        margin=dict(l=10, r=10, t=30, b=10),
        template="plotly_dark",
        paper_bgcolor="#0b1225",
        plot_bgcolor="#0b1225",
        yaxis_title="RSI",
    )
    return fig


def volume_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=df.index,
            y=df["volume"],
            marker=dict(color="#38bdf8"),
            name="Volume",
        )
    )
    fig.update_layout(
        height=200,
        margin=dict(l=10, r=10, t=30, b=10),
        template="plotly_dark",
        paper_bgcolor="#0b1225",
        plot_bgcolor="#0b1225",
        yaxis_title="Volume",
    )
    return fig


def metric_card(title: str, value: str, delta: str | None = None):
    delta_html = f"<span class='highlight'>{delta}</span>" if delta else ""
    st.markdown(
        f"<div class='metric-card'><div class='metric-label'>{title}</div><div class='metric-value'>{value}</div>{delta_html}</div>",
        unsafe_allow_html=True,
    )


def strategy_grid(signal_map) -> None:
    cols = st.columns(3)
    items = list(signal_map.items())
    for idx, (name, label) in enumerate(items):
        with cols[idx % 3]:
            st.markdown(f"<div class='signal-chip'><strong>{label}</strong><br><small>{name}</small></div>", unsafe_allow_html=True)


st.title("📈 StraddleAI — Options Intelligence")
st.caption("Live-inspired analytics, strategy stacking, and risk-aware guidance for options traders.")

with st.sidebar:
    st.subheader("Data")
    source = st.radio("Select feed", ["Bundled snapshot", "Alpha Vantage (live pull)"])
    api_key = st.text_input("Alpha Vantage API key", type="password")
    symbol = st.text_input("Ticker (e.g., NVDA)", value="AAPL")
    horizon_hours = st.slider("Time window (hours)", 24, 240, 72, step=24)
    risk_profile = st.selectbox("Risk stance", ["low", "medium", "high"], index=1)
    starting_equity = st.number_input("Starting balance", min_value=1000, value=10000, step=1000)

raw_df = load_data(source, api_key, symbol)
window_df = raw_df.tail(horizon_hours)

kpis = compute_kpis(window_df)
final_balance, equity_curve = portfolio_projection(window_df, starting_equity)
risk_stats = risk_statistics(equity_curve)
latest_row = window_df.iloc[-1]

col1, col2, col3, col4 = st.columns(4)
with col1:
    metric_card("Last Price", f"${kpis.latest_price:,.2f}")
with col2:
    metric_card("Window Change", f"{kpis.pct_change*100:+.2f}%", delta=f"Volatility {kpis.volatility*100:.2f}%")
with col3:
    metric_card("Trend Bias", f"SMA10 {kpis.rolling_mean:,.2f}", delta=f"±{kpis.rolling_std:,.2f} σ")
with col4:
    metric_card("Equity Projection", f"${final_balance:,.0f}", delta=f"Sharpe {risk_stats['sharpe']:.2f} | DD {risk_stats['max_drawdown']*100:.1f}%")

st.markdown("### Market Pulse")
chart_col, rsi_col = st.columns([2.2, 1])
with chart_col:
    st.plotly_chart(price_chart(window_df), use_container_width=True)
with rsi_col:
    st.plotly_chart(rsi_chart(window_df), use_container_width=True)
    st.plotly_chart(volume_chart(window_df), use_container_width=True)

st.markdown("### Strategy Stack")
signals = strategy_signal_table(latest_row)
strategy_grid(signals)

st.markdown("### Guidance")
rec = recommend_action(latest_row, risk_profile)
st.success(rec)

st.markdown("### Equity Curve")
fig_equity = go.Figure()
fig_equity.add_trace(go.Scatter(x=window_df.index, y=equity_curve, mode="lines", line=dict(color="#34d399", width=3)))
fig_equity.update_layout(
    height=280,
    margin=dict(l=10, r=10, t=30, b=20),
    template="plotly_dark",
    paper_bgcolor="#0b1225",
    plot_bgcolor="#0b1225",
    yaxis_title="Projected Balance",
)
st.plotly_chart(fig_equity, use_container_width=True)

st.markdown("### Data Preview")
st.dataframe(window_df.tail(20))

st.caption(
    f"Window: {kpis.sample_start.strftime('%Y-%m-%d %H:%M')} → {kpis.sample_end.strftime('%Y-%m-%d %H:%M')} | "
    "Alpha Vantage fetch is optional and uses the free tier; keep an eye on rate limits."
)
