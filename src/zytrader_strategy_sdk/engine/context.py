"""最小策略上下文 — 满足 StrategyContext 协议的单机实现。"""
from datetime import date
from ..types import Symbol, OrderIntent, Trade, Position, OrderSide
from ..sizing import calc_position_size


class MinimalContext:
    """满足 StrategyContext 协议的最小实现，用于本地单机回测。"""

    def __init__(self, initial_cash: float = 1_000_000, commission_rate: float = 0.0003):
        self.strategy_id = "standalone"
        self.mode = "backtest"
        self._cash = initial_cash
        self._initial_cash = initial_cash
        self._positions: dict[Symbol, Position] = {}
        self._trades: list[Trade] = []
        self._trade_counter = 0
        self._order_counter = 0
        self._commission_rate = commission_rate
        self._current_date: date | None = None
        self._max_drawdown = 0.0
        self._peak_nav = initial_cash

    # --- 下单 ---
    async def buy(self, symbol, price, quantity, reason="") -> OrderIntent | None:
        if quantity <= 0:
            return None
        cost = price * quantity
        commission = cost * self._commission_rate
        total = cost + commission
        if total > self._cash:
            return None
        self._cash -= total
        self._order_counter += 1
        self._trade_counter += 1

        sym_code = symbol.code if hasattr(symbol, 'code') else str(symbol)
        sym = Symbol(sym_code)
        if sym in self._positions:
            pos = self._positions[sym]
            new_cost = pos.avg_cost * pos.quantity + cost
            pos.quantity += quantity
            pos.avg_cost = new_cost / pos.quantity if pos.quantity > 0 else 0
        else:
            self._positions[sym] = Position(
                symbol=sym, quantity=quantity, avg_cost=price,
                market_value=cost, unrealized_pnl=0.0, realized_pnl=0.0
            )

        trade = Trade(
            trade_id=f"T{self._trade_counter:06d}",
            order_id=f"O{self._order_counter:06d}",
            symbol=sym, side=OrderSide.BUY,
            quantity=quantity, price=price, amount=cost,
            commission=commission, stamp_tax=0.0,
            trade_date=self._current_date,
        )
        self._trades.append(trade)
        return None

    async def sell(self, symbol, price, quantity, reason="") -> OrderIntent | None:
        if quantity <= 0:
            return None
        sym_code = symbol.code if hasattr(symbol, 'code') else str(symbol)
        sym = Symbol(sym_code)
        if sym not in self._positions or self._positions[sym].quantity < quantity:
            return None
        revenue = price * quantity
        commission = revenue * self._commission_rate
        self._cash += revenue - commission
        self._order_counter += 1
        self._trade_counter += 1

        pos = self._positions[sym]
        pos.quantity -= quantity
        if pos.quantity <= 0:
            del self._positions[sym]

        trade = Trade(
            trade_id=f"T{self._trade_counter:06d}",
            order_id=f"O{self._order_counter:06d}",
            symbol=sym, side=OrderSide.SELL,
            quantity=quantity, price=price, amount=revenue,
            commission=commission, stamp_tax=0.0,
            trade_date=self._current_date,
        )
        self._trades.append(trade)
        return None

    async def sell_all(self, symbol, price, reason="") -> OrderIntent | None:
        sym_code = symbol.code if hasattr(symbol, 'code') else str(symbol)
        sym = Symbol(sym_code)
        if sym in self._positions:
            return await self.sell(sym, price, self._positions[sym].quantity, reason)
        return None

    async def buy_by_portfolio_ratio(self, symbol, price, ratio, reason="") -> OrderIntent | None:
        qty = int(self._cash * ratio / price / 100) * 100
        if qty > 0:
            return await self.buy(symbol, price, qty, reason)
        return None

    # --- 查询 ---
    @property
    def positions(self) -> dict[Symbol, Position]:
        return self._positions

    def has_position(self, symbol) -> bool:
        sym_code = symbol.code if hasattr(symbol, 'code') else str(symbol)
        return Symbol(sym_code) in self._positions

    def get_position(self, symbol) -> Position | None:
        sym_code = symbol.code if hasattr(symbol, 'code') else str(symbol)
        return self._positions.get(Symbol(sym_code))

    @property
    def cash(self) -> float:
        return self._cash

    @property
    def total_value(self) -> float:
        return self._cash + self.market_value

    @property
    def nav(self) -> float:
        return self.total_value

    @property
    def market_value(self) -> float:
        return sum(p.market_value for p in self._positions.values())

    @property
    def max_drawdown(self) -> float:
        return self._max_drawdown

    @property
    def cumulative_return(self) -> float:
        return self.nav / self._initial_cash - 1 if self._initial_cash > 0 else 0

    @property
    def current_date(self) -> date | None:
        return self._current_date

    # --- 辅助 ---
    def factor(self, symbol, name, period=None) -> float:
        return 0.0

    def get_stock_pool(self, name="") -> list:
        return list(self._positions.keys())

    def rank_by(self, universe=None, factors=None, top_n=10, method="zscore") -> list:
        if factors is None: factors = []
        if universe is None: universe = list(self._positions.keys())
        return [(s, 0.0) for s in universe[:top_n]]

    def is_rebalance_day(self, frequency="daily") -> bool:
        if frequency == "daily": return True
        if frequency == "weekly":
            return self._current_date.weekday() == 0 if self._current_date else True
        if frequency == "monthly":
            return self._current_date.day <= 7 if self._current_date else True
        return True

    def calc_position_size(self, price, portfolio_ratio=0.1, max_single_stock_ratio=0.3) -> int:
        return calc_position_size(self._cash, price, portfolio_ratio, max_single_stock_ratio)

    def mark_to_market(self, snapshot):
        total_mv = 0.0
        for sym, pos in self._positions.items():
            bar = snapshot.bars.get(sym)
            if bar:
                pos.market_value = pos.quantity * bar.close
                pos.unrealized_pnl = pos.market_value - pos.avg_cost * pos.quantity
                total_mv += pos.market_value
        current_nav = self._cash + total_mv
        if current_nav > self._peak_nav:
            self._peak_nav = current_nav
        drawdown = (self._peak_nav - current_nav) / self._peak_nav if self._peak_nav > 0 else 0
        if drawdown > self._max_drawdown:
            self._max_drawdown = drawdown
