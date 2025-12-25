"""Utility helpers for the StraddleAI Streamlit dashboard."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Tuple

import numpy as np
import pandas as pd

from risk.risk_management import compute_max_drawdown, compute_sharpe_ratio, get_risk_profile
from strategies.ensemble import compute_all_strategy_signals


@dataclass
class KPIBundle:
    latest_price: float
    pct_change: float
    volatility: float
    rolling_mean: float
    rolling_std: float
    sample_start: pd.Timestamp
    sample_end: pd.Timestamp


def load_market_snapshot(csv_path: str = "final_indicators.csv") -> pd.DataFrame:
    """Load and clean the bundled indicator snapshot.

    The CSV ships with an index column and several engineered indicators. This function
    ensures the dataframe is sorted by time, removes infinite values, and forward-fills
    lightweight gaps so downstream visualisations stay smooth.
    """
    df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    df.sort_index(inplace=True)
    df.replace([np.inf, -np.inf], np.nan, inplace=True)
    df = df.ffill().bfill()
    return df


def compute_kpis(df: pd.DataFrame) -> KPIBundle:
    """Calculate key metrics for the selected window."""
    latest_price = float(df["close"].iloc[-1])
    pct_change = float((df["close"].iloc[-1] - df["close"].iloc[0]) / df["close"].iloc[0])
    volatility = float(df["return"].std())
    rolling_mean = float(df["close"].rolling(20).mean().iloc[-1])
    rolling_std = float(df["close"].rolling(20).std().iloc[-1])
    return KPIBundle(
        latest_price=latest_price,
        pct_change=pct_change,
        volatility=volatility,
        rolling_mean=rolling_mean,
        rolling_std=rolling_std,
        sample_start=df.index[0],
        sample_end=df.index[-1],
    )


def portfolio_projection(df: pd.DataFrame, initial_balance: float) -> Tuple[float, Iterable[float]]:
    """Generate a simple projected equity curve from cumulative returns."""
    cumulative_returns = (1 + df["return"]).cumprod()
    balances = cumulative_returns * initial_balance
    return float(balances.iloc[-1]), balances


def recommend_action(row: pd.Series, risk_profile: str) -> str:
    """Provide a friendly recommendation string from core indicators."""
    risk_profile = risk_profile.lower()
    close = row["close"]
    sma_10 = row.get("SMA_10", close)
    rsi = row.get("RSI_14", 50)

    direction = "Buy"
    reason = "price is holding above its short-term trend"

    if close < sma_10 * 0.99:
        direction = "Sell"
        reason = "price slipped under the 10-period average"
    elif 45 <= rsi <= 55:
        direction = "Hold"
        reason = "momentum is balanced"
    elif rsi < 40:
        direction = "Buy"
        reason = "RSI suggests the market is oversold"
    elif rsi > 70:
        direction = "Sell"
        reason = "RSI is overheated"

    risk_copy = get_risk_profile(risk_profile)
    size = risk_copy["position_size_pct"] * 100
    stop = risk_copy["stop_loss_pct"] * 100
    take = risk_copy["take_profit_pct"] * 100

    return (
        f"{direction} — {reason}. With a {risk_profile} stance, consider sizing trades at"
        f" ~{size:.1f}% of capital with a {stop:.0f}% stop and {take:.0f}% take-profit."
    )


def strategy_signal_table(row: pd.Series) -> Dict[str, str]:
    """Map ensemble strategy signals to emoji labels for the UI."""
    state = np.array([row["close"], row.get("return", 0.0), row.get("RSI_14", 50.0)])
    signals = compute_all_strategy_signals(state)
    label_map = {1: "✅ Buy", 0: "⏸️ Hold", -1: "⚠️ Sell"}
    return {name: label_map.get(signal, "⏸️ Hold") for name, (signal, _) in signals.items()}


def risk_statistics(balances: Iterable[float]) -> Dict[str, float]:
    """Compute portfolio-level risk statistics."""
    balance_series = np.array(list(balances))
    return {
        "sharpe": float(compute_sharpe_ratio(balance_series)),
        "max_drawdown": float(compute_max_drawdown(balance_series)),
    }
