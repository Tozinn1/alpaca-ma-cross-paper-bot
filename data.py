"""Hourly candles, no Alpaca key needed for data.

Primary for backtest / watch mode: Coinbase public candles (no key).
Live-paper mode uses Alpaca crypto data when APCA keys are set (see bot.py).
Coinbase product ids: BTC-USD, ETH-USD. Granularity 3600 = 1 hour.
"""
import time
import requests
import pandas as pd
from datetime import datetime, timezone, timedelta

COINBASE = "https://api.exchange.coinbase.com/products/{}/candles"

MAP = {"BTC/USD": "BTC-USD", "ETH/USD": "ETH-USD"}


def fetch_coinbase(symbol, days=180):
    product = MAP[symbol]
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    frames = []
    # Coinbase returns max 300 candles per call; walk backwards in chunks
    cursor_end = end
    while cursor_end > start:
        cursor_start = max(start, cursor_end - timedelta(hours=300))
        params = {
            "granularity": 3600,
            "start": cursor_start.isoformat(),
            "end": cursor_end.isoformat(),
        }
        r = requests.get(COINBASE.format(product), params=params, timeout=20)
        r.raise_for_status()
        rows = r.json()
        if not rows:
            break
        frames.extend(rows)
        cursor_end = cursor_start
        time.sleep(0.2)
    if not frames:
        raise RuntimeError(f"No Coinbase candles for {symbol}")
    df = pd.DataFrame(frames, columns=["time", "low", "high", "open", "close", "volume"])
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.sort_values("time").drop_duplicates("time").reset_index(drop=True)
    return df[["time", "open", "high", "low", "close", "volume"]]
