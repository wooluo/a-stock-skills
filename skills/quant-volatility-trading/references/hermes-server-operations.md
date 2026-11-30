# Hermes Agent Server — Quantitative Operations

The Hermes agent server (this machine) can run buy_scanner.py, sell_monitor.py, and custom analysis scripts independently, using synced kline_cache data from T490. This is useful when T490 is unreachable (SSH down, reboot, network issues).

## One-Time Setup

```bash
# Install data-fetching dependency (for K-line updates)
pip3 install mootdx pandas stockstats --break-system-packages
```

## What Works

| Task | Command | Notes |
|------|---------|-------|
| V7.1 buy scan | `cd ~/oddindicators/scripts && python3 buy_scanner.py full` | Reads klines_cache, no API calls |
| Sell monitor | `cd ~/oddindicators/scripts && python3 sell_monitor.py` | Same as above |
| Custom quant analysis | Python scripts using klines_cache + stock_volatility_tiers.json | No thsdk needed |
| K-line incremental update | Custom script using mootdx + ThreadPoolExecutor | ~55 stocks/s, 8 workers safe |

## What Does NOT Work

| Task | Why |
|------|-----|
| quant_models_v2.py | Only on T490 (`~/oddindicators/scripts/quant_models_v2.py`) |
| thsdk-based operations | thsdk not installed, requires T490 license |
| Data from scratch | No thsdk for stock list enumeration |
| tag_based_backtest.py | Heavy compute, needs T490 |

## K-line Incremental Update Pattern

When klines_cache is stale (more than 1 trading day behind), use mootdx to update:

```python
from concurrent.futures import ThreadPoolExecutor
from mootdx.quotes import Quotes

# For each file in klines_cache:
# 1. Read last date from JSON
# 2. If last_date < target_date, fetch new bars via mootdx
# 3. Append and save
# Workers: 8 (safe, no IP ban from mootdx TCP)
# Rate: ~55 stocks/s, ~90s for full 5287 set
# Expected errors: ~30% (transient TCP issues with concurrent access)
```

Key pitfall: 8 concurrent mocdx connections cause ~30% transient failures. For critical stocks, verify individually after bulk update.

## Data Sync Pattern

T490 → Hermes server data flows:
- `data/klines_cache/` — K-line JSON files (synced periodically)
- `data/stock_volatility_tiers.json` — Volatility tiers
- `data/buy_candidates.json` — Scan output (written locally)
- `data/stock_pool_tags.json` — Stock labels (from T490)

## Kline Cache Format

```json
{"code": "600036", "name": "招商银行", "fetched_at": "...",
 "count": 5783,
 "klines": [{"date": "2002-04-09", "open": 10.51, "high": 10.88,
             "low": 10.51, "close": 10.66, "volume": 414108800}]}
```

Always access via `data.get('klines', [])`, not direct list indexing.
