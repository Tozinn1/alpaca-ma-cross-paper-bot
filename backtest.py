"""Backtest the exact video rule on hourly BTC + ETH.

Replay: SMA20/SMA50 crossover, $1,000 per symbol per fresh bullish cross
(from a $10,000 paper bank, $5,000 allocated per symbol in this replay),
close on bearish cross, 0.25% fee per side. No leverage, no shorting.
Prints per-symbol and combined stats vs buy-and-hold.
Usage: python3 backtest.py [--days 180]
"""
import argparse
import yaml
import pandas as pd
from data import fetch_coinbase
from strategy import add_signals

with open("config.yaml") as f:
    CFG = yaml.safe_load(f)


def backtest_symbol(df, alloc, fee_pct):
    df = add_signals(df, CFG["fast_ma"], CFG["slow_ma"]).dropna().reset_index(drop=True)
    cash, qty, trades, equity_curve = alloc, 0.0, [], []
    peak, max_dd = alloc, 0.0
    for _, row in df.iterrows():
        price = row["close"]
        if row["bullish_cross"] and qty == 0:
            spend = min(cash, CFG["trade_usd_per_symbol"])
            if spend <= 0:
                continue
            qty = spend * (1 - fee_pct) / price
            cash -= spend
            entry_cost = spend
            trades.append({"type": "BUY", "time": str(row["time"]), "price": price, "qty": qty})
        elif row["bearish_cross"] and qty > 0:
            proceeds = qty * price * (1 - fee_pct)
            pnl = proceeds - entry_cost
            cash += proceeds
            trades.append({"type": "SELL", "time": str(row["time"]), "price": price,
                           "pnl": round(pnl, 2)})
            qty = 0.0
    final = cash + qty * df.iloc[-1]["close"]
    # buy-and-hold on same alloc
    bh = alloc * (df.iloc[-1]["close"] / df.iloc[0]["close"])
    # max drawdown on equity curve (cash + holdings marked hourly)
    cash2, qty2, eq = alloc, 0.0, []
    for _, row in df.iterrows():
        if row["bullish_cross"] and qty2 == 0:
            qty2 = CFG["trade_usd_per_symbol"] * (1 - fee_pct) / row["close"]
            cash2 = alloc - CFG["trade_usd_per_symbol"]
        elif row["bearish_cross"] and qty2 > 0:
            cash2 = cash2 + qty2 * row["close"] * (1 - fee_pct)
            qty2 = 0.0
        eq.append(cash2 + qty2 * row["close"])
    s = pd.Series(eq)
    dd = (s / s.cummax() - 1).min()
    sells = [t for t in trades if t["type"] == "SELL"]
    wins = sum(1 for t in sells if t.get("pnl", 0) > 0)
    return {
        "final": round(final, 2), "return_pct": round((final / alloc - 1) * 100, 2),
        "buy_hold": round(bh, 2), "buy_hold_pct": round((bh / alloc - 1) * 100, 2),
        "max_dd_pct": round(dd * 100, 2), "trades": len(trades),
        "round_trips": len(sells), "wins": wins,
        "win_rate_pct": round(100 * wins / len(sells), 1) if sells else 0.0,
        "last_price": round(float(df.iloc[-1]["close"]), 2),
        "bars": len(df), "trade_log": trades,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=180)
    args = ap.parse_args()
    print(f"Backtest: SMA{CFG['fast_ma']}/SMA{CFG['slow_ma']} hourly, {args.days}d, "
          f"fee {CFG['fee_pct']*100:.2f}%/side, ${CFG['trade_usd_per_symbol']:.0f}/symbol")
    total_final, total_alloc = 0.0, 0.0
    for sym in CFG["symbols"]:
        alloc = CFG["start_equity_usd"] / len(CFG["symbols"])
        df = fetch_coinbase(sym, days=args.days)
        r = backtest_symbol(df, alloc, CFG["fee_pct"])
        total_final += r["final"]; total_alloc += alloc
        print(f"\n{sym}  bars={r['bars']}  last=${r['last_price']:,}")
        print(f"  bot: ${r['final']:,}  ({r['return_pct']:+.2f}%)  "
              f"buy&hold: ${r['buy_hold']:,} ({r['buy_hold_pct']:+.2f}%)")
        print(f"  max drawdown {r['max_dd_pct']:.2f}%  |  signals {r['trades']}  "
              f"round trips {r['round_trips']}  wins {r['wins']} ({r['win_rate_pct']}%)")
    print(f"\nCOMBINED: ${total_final:,.2f} on ${total_alloc:,.2f} "
          f"({(total_final/total_alloc-1)*100:+.2f}%) over {args.days} days")
    print("Paper only — this is a backtest, not a promise. No live money.")


if __name__ == "__main__":
    main()
