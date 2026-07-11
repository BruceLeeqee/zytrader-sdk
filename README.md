# ZyTrader Strategy SDK

**Write once, backtest locally, deploy to cloud.**

`zytrader-strategy-sdk` is a pure Python quantitative strategy development framework.
Write strategy code, validate locally, accelerate in the cloud — seamless end-to-end.

## Quick Start

```bash
pip install zytrader-strategy-sdk
```

```python
# my_strategy.py
from zytrader_strategy_sdk import strategy, sma, cross_above, calc_position_size
import numpy as np

@strategy(name="MA Crossover", period="1d")
class MACrossStrategy:
    def __init__(self):
        self.history = {}

    async def on_bar(self, ctx, snapshot):
        for sym, bar in snapshot.bars.items():
            self.history.setdefault(sym.code, []).append(bar.close)
            closes = np.array(self.history[sym.code][-50:])
            if len(closes) < 20: continue

            ma5, ma20 = sma(closes, 5), sma(closes, 20)
            if cross_above(ma5, ma20)[-1] and not ctx.has_position(sym):
                qty = ctx.calc_position_size(bar.close, 0.1)
                await ctx.buy(sym, bar.close, qty)
            elif cross_below(ma5, ma20)[-1]:
                await ctx.sell_all(sym, bar.close)
```

```bash
$ zybt my_strategy.py

==================================================
 Strategy:     MA Crossover
 Initial Cash: 1,000,000
 Final NAV:    1,036,441
 Total Return: +3.64%
 Sharpe Ratio: 1.55
 Total Trades: 69
 Elapsed:      0.08s
==================================================
```

## Features

- **Strategy Protocol** — define strategies via `Protocol`, not inheritance
- **Local Engine** — single-machine backtest, zero server dependency
- **100+ Technical Indicators** — SMA, EMA, RSI, MACD, Bollinger, ATR, crossover detection
- **Multi-Factor Ranking** — Z-score / percentile with configurable weights
- **Position Sizing** — portfolio-ratio, equal-weight, Kelly, risk-based
- **Cloud Client** — deploy to zytrader cloud for full data + distributed engine
- **Pure Domain Types** — `Symbol`, `Bar`, `OrderIntent`, `Trade`, `Position`

## CLI

```bash
zybt strategy.py                     # built-in sample data
zybt strategy.py --data ./my_data    # custom data directory
zybt strategy.py --cash 500000       # custom initial cash
zybt strategy.py --days 120          # custom trading days
zybt strategy.py --json --quiet      # JSON output for scripting
```

## API

```python
from zytrader_strategy_sdk import (
    # Decorator
    strategy,

    # Indicators
    sma, ema, wma,          # trend
    rsi, macd, stochastic,  # momentum
    bollinger, atr,         # volatility
    cross_above, cross_below,  # crossover

    # Ranking & Sizing
    rank_by, calc_position_size,
)

# Local backtest
from zytrader_strategy_sdk.engine import run_backtest, MinimalContext

# Cloud backtest (requires license key)
from zytrader_strategy_sdk.cloud import CloudClient
```

## Architecture

```
zytrader_strategy_sdk/
├── protocol.py         # StrategyProtocol, StrategyContext
├── types.py            # Symbol, Bar, MarketSnapshot, Trade, Position...
├── decorators.py       # @strategy decorator
├── indicators/         # SMA, EMA, RSI, MACD, Bollinger, ATR, crossover
├── ranking.py          # Multi-factor ranking
├── sizing.py           # Position sizing
├── engine/             # Local backtest engine
│   ├── context.py      # MinimalContext (standalone)
│   └── loop.py         # Backtest loop + strategy loader
├── data/               # Data layer
│   ├── sample.py       # Mock data generator
│   └── local_store.py  # Parquet/CSV reader
└── cloud/              # Cloud client
    └── client.py       # CloudClient (API)
```

## Examples

```bash
zybt examples/01_ma_crossover.py       # Dual MA crossover
zybt examples/02_momentum_rotation.py  # Weekly momentum rotation
zybt examples/03_mean_reversion.py     # Bollinger Band mean reversion
```

## License

MIT — Free to use, modify, and distribute.
