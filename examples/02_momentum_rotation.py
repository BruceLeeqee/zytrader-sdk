"""
Example 2: Momentum Rotation Strategy.

Weekly rebalancing: buy top N stocks by momentum score, sell the rest.
Uses multi-factor ranking (6-month return, 3-month return, volatility adjustment).

Equivalent to the momentum rotation strategy used in correctness verification
for Phase 3 of the migration plan.
"""

from zytrader_strategy_sdk import (
    StrategyProtocol,
    StrategyContext,
    MarketSnapshot,
    Symbol,
    FactorWeight,
    strategy,
    calc_equal_weight_shares,
)


@strategy(
    name="Momentum Rotation",
    period="1d",
    description="Weekly momentum rotation: buy top 20 stocks, rebalance weekly",
    version="1.0.0",
)
class MomentumRotationStrategy:
    """
    Buy top 20 stocks by composite momentum score.
    Rebalance weekly on Monday (or first trading day of week).
    """

    def __init__(
        self,
        top_n: int = 20,
        momentum_weight: float = 0.7,
        volatility_weight: float = -0.3,  # negative = prefer lower volatility
    ):
        self._top_n = top_n
        self._held_symbols: set[Symbol] = set()

        self._factors = [
            FactorWeight(name="return_6m", weight=momentum_weight * 0.6),
            FactorWeight(name="return_3m", weight=momentum_weight * 0.4),
            FactorWeight(name="volatility_1m", weight=volatility_weight),
        ]

    @property
    def name(self) -> str:
        return f"MomentumRotation_Top{self._top_n}"

    @property
    def wants_vectorized(self) -> bool:
        return False

    @property
    def required_factors(self) -> list[str]:
        return [f.name for f in self._factors]

    async def on_start(self, ctx: StrategyContext) -> None:
        self._held_symbols = set()

    async def on_selection(self, ctx: StrategyContext) -> None:
        """
        On rebalance day: rank all stocks, buy top N, sell the rest.
        """
        if not ctx.is_rebalance_day("weekly"):
            return

        universe = ctx.get_stock_pool("沪深300")

        # Multi-factor ranking
        ranked = ctx.rank_by(
            universe=universe,
            factors=self._factors,
            top_n=self._top_n,
        )

        new_symbols = {s for s, _ in ranked}

        # Sell stocks no longer in top N
        to_sell = self._held_symbols - new_symbols
        for symbol in to_sell:
            if ctx.has_position(symbol):
                await ctx.sell_all(
                    symbol=symbol,
                    reason="Rotated out of top N",
                )

        # Buy new top N stocks
        to_buy = new_symbols - self._held_symbols
        if to_buy:
            # Get current prices from context
            prices = {}
            for symbol in to_buy:
                pos = ctx.get_position(symbol)
                if pos is None:
                    # Use last close price; in practice, use current snapshot
                    prices[symbol.code] = 0.0  # will be resolved by engine

            # Equal-weight the new positions
            num_positions = len(new_symbols)
            per_position_cash = ctx.cash / max(num_positions, 1) * 0.95  # 5% buffer

            for symbol in to_buy:
                # Let the engine resolve exact price/quantity
                await ctx.buy_by_portfolio_ratio(
                    symbol=symbol,
                    price=0.0,  # market order
                    ratio=0.95 / max(num_positions, 1),
                    reason=f"Entered top {self._top_n} momentum",
                )

        self._held_symbols = new_symbols

    async def on_bar(self, ctx: StrategyContext, snapshot: MarketSnapshot) -> None:
        """No intraday trading — only rebalance on weekly selection."""
        pass

    async def on_stop(self, ctx: StrategyContext) -> None:
        pass
