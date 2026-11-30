# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A local, real-time options/futures orderflow terminal for NIFTY, BANKNIFTY and SENSEX, built on Zerodha Kite Connect. It has two Python processes (a tick streamer and a Flask server) and a vanilla JS frontend that uses TradingView Lightweight Charts 4.1.1, loaded from the unpkg CDN.

## Commands

```bash
pip install -r requirements.txt

python update_token.py      # daily Kite access token -> KITE_ACCESS_TOKEN in .env (TOTP auto-login if configured, else menu: browser login or paste a token)
python update_token.py --access-token [XXXX]   # verify + save an existing token (hidden prompt if no value; needs only KITE_API_KEY)
python data_fetcher.py      # process 1: KiteTicker -> CSV + ws://localhost:8765 broadcast
python backend_server.py    # process 2: Flask on :8050 (consumes the ws feed + CSVs)
```

On Windows, `start_terminal.bat` runs the token step if `.env` has no `KITE_ACCESS_TOKEN`, starts both processes in separate windows, and opens the browser. `stop_terminal.bat` kills python processes whose command line contains `data_fetcher.py` or `backend_server.py`.

There is no test suite, linter, or build step. To verify a change, run the processes and open `http://localhost:8050`. `GET /api/status` shows whether the backend is connected to the live feed and which indices are cached.

Credentials live in `.env` (template: `.env.example`), loaded by `config.py` via python-dotenv. Real environment variables override `.env`. `config.get_access_token()` just returns `KITE_ACCESS_TOKEN`; `access_token.txt` is retired. `update_token.py` rewrites only the `KITE_ACCESS_TOKEN` line of `.env`. Importing `config` creates `data/`, `data/cache/` and `logs/`. Domain terms (access token vs request token vs API secret) are defined in `GLOSSARY.md`.

## Architecture

### Data flow

1. **`data_fetcher.py`**
   - Startup: for each index, it finds the nearest expiry and the ATM strike from a live spot quote. It then subscribes to spot, the nearest future, and ATM ±N strikes. N is 10 for NIFTY (step 50) and 15 for BANKNIFTY/SENSEX (step 100). Per-index settings live in a dict inside `main()`.
   - `on_ticks`: classifies volume using the previous tick's best bid/ask. `ltp >= prev best ask` counts as `buy_vol`, `ltp <= prev best bid` counts as `sell_vol`. It flattens 5 depth levels into `bid_price_i/bid_qty_i/ask_price_i/ask_qty_i`.
   - Each tick dict goes to two places:
     - A buffer that a background thread flushes to `data/{index}/kite_ticks_YYYYMMDD.csv`, every 50 ticks or 1.5 s.
     - A JSON broadcast to all WebSocket clients on port 8765.
   - A watchdog covers market hours (09:15–15:30) and exits the process at 15:35.
2. **`backend_server.py`** (one large file of about 3.7k lines)
   - At import time it starts two daemon threads:
     - One listens to `ws://localhost:8765` and reconnects every 5 s when the feed is down.
     - One drains the incoming queue into `LIVE_TICKS[index]`. It routes each tick to an index by substring of the symbol name (SENSEX/BSE, BANK, NIFTY).
   - Also at import, it loads the Kite instrument map, using the daily pickle cache in `data/cache/instruments_map_YYYYMMDD.pkl`.
   - `load_tick_data(index)` is the single source of truth for chart data. On first call it builds `TICK_DATA_CACHE[index]['df']` from three sources:
     - Optional multi-day history from `HISTORICAL_DATA_DIR` (folders named `YYYY-MM-DD`)
     - Past-day CSVs in `data/{index}/`. Each is resampled to 1-minute bars once and cached as `data/cache/{index}_{YYYY-MM-DD}.pkl`.
     - Today's raw CSV
   - After that first build, each call appends whatever new ticks are in `LIVE_TICKS[index]` and then clears them.
   - So the in-memory df mixes raw ticks (today) with pre-resampled 1-minute rows (past days), and both use the same columns.
3. **Frontend**: `templates/index.html` plus `static/app.js`.
   - Creates 6 synchronized Lightweight Charts:
     - Spot, options CVD and options OI in the left column
     - Futures, futures CVD and futures OI in the right column
   - Below the charts sits the "Options Capital Dashboard" (₹ Cr flows).
   - `updateLoop` polls `/api/tv/chart/{index}/spot/{tf}` every 2 s using `setTimeout`.
   - When you change `app.js`, bump the `?v=` cache-buster on its `<script>` tag in `index.html`.

### Backend endpoints

- `/api/tv/chart/<index>/<symbol>/<tf>` is the main one the UI uses.
  - It calls `generate_tv_json()`, a very large function (lines ~2183–3630) that builds the JSON for all 6 charts and the dashboard in a single response.
  - Responses are cached in `TV_JSON_CACHE` for 15 s per `(index, symbol, tf)`. The cache is cleared once it holds more than 50 keys.
  - `preload_historical_caches()` pre-warms NIFTY spot at 5Min and 1Min on startup.
- Timeframes arrive as `1m/5m/15m/1h/4h` and are normalized to pandas aliases (`1Min`, `5Min`, `15Min`, `1h`, `4h`). The same normalization is repeated in several places.
- `/api/chart/...`, `/api/chart/<index>/spot/<tf>` and `/api/chart/<index>/oi/<tf>` are older Plotly-figure endpoints. They return Plotly JSON, which is why `plotly` is in the requirements.
- `/api/symbols/<index>` and `/api/status` are small helper endpoints.

### Indicators

- `smc_orderflow_indicators.py` holds pure pandas functions that take an OHLC df with `cum_delta`/`rvol` columns:
  - Swings, BOS/CHoCH, FVG, order blocks, liquidity sweeps, CVD divergence, and `align_multi_timeframes` (prefixes columns with `5m_`/`15m_`)
- `backend_server.py` also has its own SMC helpers: `get_smc_order_blocks` and `get_multi_tf_smc_levels`, which builds 5M/15M/1H/4H OB/FVG levels. It also has market-profile and level helpers such as `compute_profile_levels` and `get_multi_day_mp_levels`. Each of these has its own module-level dict cache, keyed by date.

### Gotchas

- `generate_spot_figure` is defined twice in `backend_server.py`. The second definition (line ~1579) wins.
- `CACHE_DIR` is assigned twice in `backend_server.py`. The second assignment hardcodes `<repo>/data/cache` and ignores `config.CACHE_DIR`.
- All data paths filter to market hours with `between_time('09:15', '15:30')`. Timestamps are naive local (IST) time.
- Spot symbols are hardcoded strings: `NSE:NIFTY 50`, `NSE:NIFTY BANK`, `BSE:SENSEX`. Futures and options use Kite tradingsymbols.
- Options capital math:
  - Buy-side value = lots × lot size × LTP.
  - Sell-side value = an assumed SPAN margin per lot (about ₹1.30L NIFTY, ₹1.40L BANKNIFTY, ₹1.20L SENSEX).
  - Net flow = (CE buy + PE sell) − (CE sell + PE buy), shown in ₹ Cr.
- Never commit `.env`, `data/`, `*.csv` or `*.pkl` (all already in `.gitignore`).
