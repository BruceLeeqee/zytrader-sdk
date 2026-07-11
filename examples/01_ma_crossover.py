"""
Example 1: Dual Moving Average Crossover Strategy.

Classic trend-following strategy:
- BUY when fast MA crosses ABOVE slow MA
- SELL when fast MA crosses BELOW slow MA

Equivalent to the Java strategy used for correctness verification
in Phase 3 of the migration plan.

Usage:
    strategy = MACrossoverStrategy(fast=5, slow=20)
    # Pass to trading engine: engine.run(strategy, config)
"""

from zytrader_strategy_sdk import (
    StrategyProtocol,
    StrategyContext,
    MarketSnapshot,
    Symbol,
    strategy,
    sma,
    cross_above,
    cross_below,
    calc_position_size,
)


@strategy(
    name="MA Crossover",
    period="1d",
    description="Dual moving average crossover with configurable fast/slow periods",
    version="1.0.0",
)
class MACrossoverStrategy:
    """Dual MA crossover — the baseline strategy for engine correctness verification."""

    def __init__(self, fast: int = 5, slow: int = 20, allocation: float = 0.1):
        self._fast = fast
        self._slow = slow
        self._allocation = allocation
        self._close_history: dict[Symbol, list[float]] = {}

    @property
    def name(self) -> str:
        return f"MA_Crossover_{self._fast}_{self._slow}"

    @property
    def wants_vectorized(self) -> bool:
        return False

    @property
    def required_factors(self) -> list[str]:
        return ["close"]

    async def on_start(self, ctx: StrategyContext) -> None:
        self._close_history = {}

    async def on_selection(self, ctx: StrategyContext) -> None:
        """Select stocks from the configured universe for today."""
        universe = ctx.get_stock_pool("沪深300")
        # Rank by recent momentum (20-day return) and select top 50
        ranked = ctx.rank_by(
            universe=universe,
            top_n=50,
        )
        # We don't hold the ranked list explicitly — on_bar filters by signal

    async def on_bar(self, ctx: StrategyContext, snapshot: MarketSnapshot) -> None:
        """
        Core trading logic: check crossover signals for each symbol.
        """
        for symbol, bar in snapshot.bars.items():
            # Maintain rolling close history
            if symbol not in self._close_history:
                self._close_history[symbol] = []
            self._close_history[symbol].append(bar.close)

            history = self._close_history[symbol]
            if len(history) < self._slow + 1:
                continue  # Not enough data yet

            import numpy as np
            closes = np.array(history, dtype=np.float64)

            ma_fast_series = sma(closes, self._fast)
            ma_slow_series = sma(closes, self._slow)

            # Check crossover at the current bar
            buy_signal = cross_above(ma_fast_series, ma_slow_series)
            sell_signal = cross_below(ma_fast_series, ma_slow_series)

            if buy_signal[-1]:
                if not ctx.has_position(symbol):
                    quantity = calc_position_size(
                        cash=ctx.cash,
                        price=bar.close,
                        portfolio_ratio=self._allocation,
                    )
                    if quantity > 0:
                        await ctx.buy(
                            symbol=symbol,
                            price=bar.close,
                            quantity=quantity,
                            reason=f"Fast MA({self._fast}) crossed above Slow MA({self._slow})",
                        )

            elif sell_signal[-1]:
                if ctx.has_position(symbol):
                    await ctx.sell_all(
                        symbol=symbol,
                        price=bar.close,
                        reason=f"Fast MA({self._fast}) crossed below Slow MA({self._slow})",
                    )

    async def on_stop(self, ctx: StrategyContext) -> None:
        pass
