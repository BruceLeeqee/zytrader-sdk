"""
Example 3: Mean Reversion Strategy.

Buy when price deviates significantly below its moving average (oversold),
sell when it reverts back to the mean.

Uses Bollinger Bands and RSI to identify oversold/overbought conditions.
"""

from zytrader_strategy_sdk import (
    StrategyProtocol,
    StrategyContext,
    MarketSnapshot,
    Symbol,
    strategy,
    sma,
    bollinger,
    rsi,
    calc_position_size,
    calc_risk_based_size,
)


@strategy(
    name="Mean Reversion",
    period="1d",
    description="Bollinger Band mean reversion with RSI confirmation",
    version="1.0.0",
)
class MeanReversionStrategy:
    """
    Buy when: price < lower Bollinger Band AND RSI < 30 (oversold)
    Sell when: price > middle Bollinger Band (reverted to mean)
    Stop loss: 5% below entry
    """

    def __init__(
        self,
        bb_period: int = 20,
        bb_std: float = 2.0,
        rsi_period: int = 14,
        rsi_oversold: float = 30.0,
        stop_loss_pct: float = 0.05,
        max_positions: int = 10,
        allocation: float = 0.1,
    ):
        self._bb_period = bb_period
        self._bb_std = bb_std
        self._rsi_period = rsi_period
        self._rsi_oversold = rsi_oversold
        self._stop_loss_pct = stop_loss_pct
        self._max_positions = max_positions
        self._allocation = allocation

        self._close_history: dict[Symbol, list[float]] = {}
        self._entry_prices: dict[Symbol, float] = {}

    @property
    def name(self) -> str:
        return f"MeanReversion_BB{self._bb_period}_RSI{self._rsi_oversold}"

    @property
    def wants_vectorized(self) -> bool:
        return False

    @property
    def required_factors(self) -> list[str]:
        return ["close"]

    async def on_start(self, ctx: StrategyContext) -> None:
        self._close_history = {}
        self._entry_prices = {}

    async def on_selection(self, ctx: StrategyContext) -> None:
        pass  # No pre-selection; scan all symbols on each bar

    async def on_bar(self, ctx: StrategyContext, snapshot: MarketSnapshot) -> None:
        import numpy as np

        for symbol, bar in snapshot.bars.items():
            # Maintain history
            if symbol not in self._close_history:
                self._close_history[symbol] = []
            self._close_history[symbol].append(bar.close)

            history = self._close_history[symbol]
            if len(history) < max(self._bb_period, self._rsi_period) + 1:
                continue

            closes = np.array(history, dtype=np.float64)

            # Compute Bollinger Bands
            middle, upper, lower = bollinger(closes, self._bb_period, self._bb_std)

            # Compute RSI
            rsi_vals = rsi(closes, self._rsi_period)

            current_close = closes[-1]
            current_lower = lower[-1] if not np.isnan(lower[-1]) else None
            current_middle = middle[-1] if not np.isnan(middle[-1]) else None
            current_rsi = rsi_vals[-1] if not np.isnan(rsi_vals[-1]) else None

            has_position = ctx.has_position(symbol)

            # ── Entry: price below lower band + RSI oversold ──
            if (
                not has_position
                and len(ctx.positions) < self._max_positions
                and current_lower is not None
                and current_rsi is not None
                and current_close < current_lower
                and current_rsi < self._rsi_oversold
            ):
                quantity = calc_position_size(
                    cash=ctx.cash,
                    price=bar.close,
                    portfolio_ratio=self._allocation,
                )
                if quantity > 0:
                    result = await ctx.buy(
                        symbol=symbol,
                        price=bar.close,
                        quantity=quantity,
                        reason=f"Mean reversion: close {current_close:.2f} < lower band {current_lower:.2f}, RSI={current_rsi:.1f}",
                    )
                    if result is not None:
                        self._entry_prices[symbol] = bar.close

            # ── Exit: reverted to middle band OR stop-loss triggered ──
            elif has_position:
                exit_signal = False
                exit_reason = ""

                # Mean reversion: price back to middle band
                if current_middle is not None and current_close >= current_middle:
                    exit_signal = True
                    exit_reason = f"Reverted to middle band: {current_close:.2f} >= {current_middle:.2f}"

                # Stop-loss
                entry = self._entry_prices.get(symbol, bar.close)
                if current_close < entry * (1 - self._stop_loss_pct):
                    exit_signal = True
                    exit_reason = f"Stop-loss: {current_close:.2f} < {entry * (1 - self._stop_loss_pct):.2f}"

                if exit_signal:
                    await ctx.sell_all(
                        symbol=symbol,
                        price=bar.close,
                        reason=exit_reason,
                    )
                    self._entry_prices.pop(symbol, None)

    async def on_stop(self, ctx: StrategyContext) -> None:
        pass
