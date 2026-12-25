"""Alpaca paper-trading cycle — one hourly check, exactly like the video.

Modes:
  --watch / --dry-run   (default): fetch prices, compute SMA20/50, print what
                        it WOULD do. Places nothing. Safe with no keys.
  --live-paper:         needs APCA_API_KEY_ID + APCA_API_SECRET_KEY for a
                        PAPER Alpaca account. Refuses any non-paper base URL.
                        Places a real paper order only on a fresh cross.

One cycle = one stateless check. Run it hourly (cron/systemd, see README).
State (open paper positions) is read from Alpaca itself, not a local file,
so a missed hour cannot double-buy.
Usage:
  python3 bot.py --watch
  python3 bot.py --live-paper   # only after Alpaca paper keys are set
"""
import argparse, json, os, sys
import requests
import yaml
import pandas as pd
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import fetch_coinbase
from strategy import add_signals, latest_signal

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.yaml")) as f:
    CFG = yaml.safe_load(f)

PAPER = "https://paper-api.alpaca.markets"


def alpaca_headers():
    return {
        "APCA-API-KEY-ID": os.environ["APCA_API_KEY_ID"],
        "APCA-API-SECRET-KEY": os.environ["APCA_API_SECRET_KEY"],
    }


def alpaca_bars(symbol, limit=100):
    """Hourly bars from Alpaca crypto data (needs paper keys)."""
    url = f"{CFG['alpaca_data_url']}/v2/crypto/bars"
    r = requests.get(url, headers=alpaca_headers(),
                     params={"symbols": symbol, "timeframe": "1Hour", "limit": limit},
                     timeout=20)
    r.raise_for_status()
    bars = r.json()["bars"][symbol]
    df = pd.DataFrame(bars)
    df["time"] = pd.to_datetime(df["t"], utc=True)
    return df.rename(columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})[
        ["time", "open", "high", "low", "close", "volume"]]


def alpaca_account():
    r = requests.get(f"{PAPER}/v2/account", headers=alpaca_headers(), timeout=20)
    r.raise_for_status()
    return r.json()


def alpaca_positions():
    r = requests.get(f"{PAPER}/v2/positions", headers=alpaca_headers(), timeout=20)
    r.raise_for_status()
    return {p["symbol"]: float(p["qty"]) for p in r.json()}


def alpaca_order(symbol, side, notional):
    # Alpaca crypto symbols are BTCUSD / ETHUSD (no slash) for orders
    sym = symbol.replace("/", "")
    r = requests.post(f"{PAPER}/v2/orders", headers=alpaca_headers(), timeout=20, json={
        "symbol": sym, "side": side, "type": "market",
        "time_in_force": "gtc", "notional": str(notional),
    })
    r.raise_for_status()
    return r.json()


def run(live):
    base = os.environ.get("APCA_API_BASE_URL", PAPER)
    if live:
        if "paper-api.alpaca.markets" not in base:
            print("REFUSED: APCA_API_BASE_URL is not the Alpaca paper URL. Live trading is never enabled.")
            return 2
        if not os.environ.get("APCA_API_KEY_ID") or not os.environ.get("APCA_API_SECRET_KEY"):
            print("Missing APCA_API_KEY_ID / APCA_API_SECRET_KEY. Set paper keys first (see README).")
            return 2
        acct = alpaca_account()
        positions = alpaca_positions()
        print(f"Alpaca PAPER account {acct.get('account_number')}  "
              f"equity ${float(acct.get('equity', 0)):,.2f}  buying power ${float(acct.get('buying_power', 0)):,.2f}")
    else:
        positions = {}
        print("WATCH mode — no orders will be placed.")

    for sym in CFG["symbols"]:
        df = alpaca_bars(sym) if live else fetch_coinbase(sym, days=10)
        # use only closed bars: drop the still-forming current hour in watch mode
        df = df.iloc[:-1] if not live else df
        sig = latest_signal(df, CFG["fast_ma"], CFG["slow_ma"])
        s = add_signals(df, CFG["fast_ma"], CFG["slow_ma"]).iloc[-1]
        held = positions.get(sym.replace("/", ""), 0) > 0
        print(f"{sym}  last ${s['close']:,.2f}  SMA20 ${s['sma_fast']:,.2f}  SMA50 ${s['sma_slow']:,.2f}  "
              f"signal={sig}  holding={held}")
        if sig == "BUY" and not held:
            if live:
                o = alpaca_order(sym, "buy", CFG["trade_usd_per_symbol"])
                print(f"  PAPER BUY ${CFG['trade_usd_per_symbol']:.0f} {sym}  order {o.get('id')} status {o.get('status')}")
            else:
                print(f"  WOULD BUY ${CFG['trade_usd_per_symbol']:.0f} of {sym}")
        elif sig == "SELL" and held:
            if live:
                o = alpaca_order(sym, "sell", CFG["trade_usd_per_symbol"])
                print(f"  PAPER SELL {sym}  order {o.get('id')} status {o.get('status')}")
            else:
                print(f"  WOULD SELL {sym} (holding in live-paper mode only)")
        else:
            print("  HOLD — no fresh cross, nothing to do.")
    print(f"Done {datetime.now(timezone.utc).isoformat()} UTC")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--live-paper", action="store_true")
    a = ap.parse_args()
    sys.exit(run(live=a.live_paper))
