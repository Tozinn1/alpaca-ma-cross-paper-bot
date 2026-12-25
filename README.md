# Alpaca MA-Cross Paper Bot

A small, open-source, **paper-trading-only** crypto bot for Alpaca. It watches
BTC/USD and ETH/USD on hourly bars and signals on a 20-hour / 50-hour
simple-moving-average crossover. It is built to be safe to run, easy to read,
and honest about what a beginner trend rule can and cannot do.

> Paper money only. Not financial advice. The bot refuses to run against a
> live (non-paper) Alpaca URL — that check is in the code, not just the docs.

## Strategy

- **Symbols:** BTC/USD, ETH/USD
- **Signal:** SMA20 crosses above SMA50 = BUY; SMA20 crosses below SMA50 =
  SELL / close; otherwise HOLD
- **Direction:** long-only, never short
- **Size:** $1,000 per symbol per fresh cross, from a $10,000 paper bank
- **Check cadence:** once an hour, on closed hourly bars only
- **Backtest fees:** 0.25% per side

## Files

- `bot.py` — one hourly cycle. `--watch` (default) needs no keys and places
  nothing; `--live-paper` needs Alpaca **paper** keys and refuses any
  non-paper URL.
- `backtest.py` — replays the exact rule on hourly history (Coinbase public
  data, no keys needed).
- `strategy.py` — the crossover logic, kept separate so it is easy to test.
- `data.py` — public hourly candles.
- `config.yaml` — every number in one place.
- `.env.example` — key template with no secrets.
- `backtest-180d.txt` — a saved 180-day backtest run, losses included.

## Run it

```bash
pip install -r requirements.txt
python3 bot.py --watch          # check right now, place nothing
python3 backtest.py --days 180  # replay the last 180 days
```

## Paper trading with Alpaca

1. Open a free Alpaca paper account at alpaca.markets and get paper API keys.
2. Copy `.env.example` to `.env` and paste the **paper** keys there — never
   live keys, and never commit `.env`.
3. Run `python3 bot.py --live-paper`, or schedule it hourly (for example with
   cron) since crypto markets never close.

The bot reads open positions from Alpaca itself, so a missed hour cannot
double-buy.

## Honest note

A 20/50 moving-average crossover is a beginner trend rule, not an edge. The
included 180-day backtest finished down about 3.3% combined while buy-and-hold
fell further — check `backtest-180d.txt` yourself before putting even paper
money behind it, and never live money on an untested rule.

## License

MIT — see [LICENSE](LICENSE).
