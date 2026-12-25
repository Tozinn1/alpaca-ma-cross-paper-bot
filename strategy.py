"""20h / 50h SMA crossover — the exact rule from the video.

Buy on a fresh bullish cross (SMA20 crosses above SMA50).
Sell / close on a fresh bearish cross (SMA20 crosses below SMA50).
Otherwise hold / do nothing. Long-only, one position per symbol.
"""
import pandas as pd


def add_signals(df, fast=20, slow=50):
    df = df.copy()
    df["sma_fast"] = df["close"].rolling(fast).mean()
    df["sma_slow"] = df["close"].rolling(slow).mean()
    df["prev_fast"] = df["sma_fast"].shift(1)
    df["prev_slow"] = df["sma_slow"].shift(1)
    df["bullish_cross"] = (df["prev_fast"] <= df["prev_slow"]) & (df["sma_fast"] > df["sma_slow"])
    df["bearish_cross"] = (df["prev_fast"] >= df["prev_slow"]) & (df["sma_fast"] < df["sma_slow"])
    return df


def latest_signal(df, fast=20, slow=50):
    """Signal on the last closed hourly bar. Returns 'BUY', 'SELL', or 'HOLD'."""
    s = add_signals(df, fast, slow).iloc[-1]
    if bool(s["bullish_cross"]):
        return "BUY"
    if bool(s["bearish_cross"]):
        return "SELL"
    return "HOLD"
