"""
Backtrader 兼容适配器。

将现有的 backtrader 策略（例如 zyback/src/main/resources/python/ 中的
5 个遗留策略）包装为 ZyTrader StrategyProtocol 实现。

这使得现有的基于 backtrader 的策略能够在新引擎中运行，
只需添加适配器包装即可，改动最小。

用法：
    from zytrader_strategy_sdk.backtrader_adapter import BacktraderAdapter
    from my_strategies import DoubleMaSignal  # 现有的 backtrader Strategy

    adapter = BacktraderAdapter(DoubleMaSignal)
    # adapter 现在满足 StrategyProtocol — 可直接传给引擎。
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


class BacktraderAdapter:
    """
    将 backtrader.Strategy 子类适配为 ZyTrader 的 StrategyProtocol。

    限制：
    - Backtrader 的 `next()` 映射为 `on_bar()`，每只股票每个 bar 调用一次。
    - 多时间框架的 backtrader 策略需要手动转换。
    - Backtrader 的 broker/order API 映射为 ZyTrader 的 OrderIntent 模型。
    - 在 backtrader 的 `__init__` 中声明的指标受支持；
      在 `next()` 中动态创建指标可能无法完全转换。
    """

    def __init__(self, bt_strategy_class: type, **strategy_kwargs: Any):
        """
        Args:
            bt_strategy_class: 一个 backtrader.Strategy 子类。
            **strategy_kwargs: 传递给策略构造函数的参数。
        """
        self._bt_class = bt_strategy_class
        self._bt_kwargs = strategy_kwargs
        self._bt_instance: Any = None
        self._ctx: Any = None
        self._symbol_map: dict[str, Any] = {}  # ZyTrader Symbol → bt 数据源

    @property
    def name(self) -> str:
        return self._bt_class.__name__

    @property
    def wants_vectorized(self) -> bool:
        return False  # backtrader 是逐 bar 的

    @property
    def required_factors(self) -> list[str]:
        # Backtrader 策略内部计算指标
        return []

    async def on_start(self, ctx: Any) -> None:
        self._ctx = ctx
        # 创建类似于 backtrader Cerebro 的最小化环境
        self._bt_instance = self._bt_class(**self._bt_kwargs)

        # 如果存在 backtrader 的 start() 方法则调用
        if hasattr(self._bt_instance, 'start'):
            self._bt_instance.start()

        logger.info("BacktraderAdapter: %s 已启动", self.name)

    async def on_selection(self, ctx: Any) -> None:
        # Backtrader 没有原生的选股概念；
        # 策略通常在 next() 中进行过滤。
        pass

    async def on_bar(self, ctx: Any, snapshot: Any) -> None:
        """
        将 ZyTrader MarketSnapshot 映射为 backtrader 的 next() 调用。

        对于快照中的每只股票，我们创建一个最小的数据源对象
        并调用 backtrader 策略的 next()。
        """
        if self._bt_instance is None:
            return

        bt = self._bt_instance

        # 在策略实例上设置 backtrader 风格的别名
        for symbol, bar in snapshot.bars.items():
            # 为 backtrader 创建一个最小的类数据对象
            class _BTLine:
                def __init__(self, arr):
                    self.array = arr
                    self._idx = -1

                def __getitem__(self, idx):
                    return self.array[idx]

                def __len__(self):
                    return len(self.array)

            # 将 ZyTrader bar 映射为 backtrader 数据源
            feed = _BTLine([
                getattr(bar, 'open', 0),
                getattr(bar, 'high', 0),
                getattr(bar, 'low', 0),
                getattr(bar, 'close', 0),
            ])

            bt.datas = [feed]  # type: ignore[attr-defined]
            bt.data = feed     # type: ignore[attr-defined]

            # 映射股票代码
            self._symbol_map[symbol.code] = feed

            # 调用 backtrader 的 next()
            if hasattr(bt, 'next'):
                bt.next()

        # 将 backtrader 的待处理订单处理为 ZyTrader OrderIntent
        await self._flush_orders(ctx)

    async def on_stop(self, ctx: Any) -> None:
        if self._bt_instance and hasattr(self._bt_instance, 'stop'):
            self._bt_instance.stop()

        logger.info("BacktraderAdapter: %s 已停止", self.name)

    async def _flush_orders(self, ctx: Any) -> None:
        """将 backtrader 的买入/卖出信号转换为 ZyTrader OrderIntent。"""
        bt = self._bt_instance
        if bt is None:
            return

        # Backtrader 策略调用 self.buy() / self.sell()
        # 这些调用会设置订单属性。我们检查待处理的订单。
        # 由于无法直接拦截 backtrader 的 buy/sell，
        # 这是一个尽力而为的映射。

        # 实际集成需要子类化 backtrader 的 Broker
        # 来拦截订单。对于适配器 MVP，策略应尽可能
        # 直接使用 ZyTrader 的 ctx.buy()/sell() API。
        pass


class BacktraderBrokerBridge:
    """
    最小化的 backtrader 兼容 Broker，将订单转发到 ZyTrader。

    策略作者可以像在 backtrader 中一样使用 `self.buy()` / `self.sell()`，
    Bridge 将其翻译为 ZyTrader OrderIntent 对象。
    """

    def __init__(self, ctx: Any):
        self._ctx = ctx
        self._pending: list[Any] = []

    def buy(
        self,
        owner: Any = None,
        data: Any = None,
        size: int | None = None,
        price: float | None = None,
        **kwargs: Any,
    ) -> Any:
        """Backtrader 兼容的 buy()。将 ZyTrader OrderIntent 加入队列。"""
        from .types import OrderIntent, OrderSide, OrderType, Symbol

        intent = OrderIntent(
            strategy_id=self._ctx.strategy_id,
            symbol=Symbol("000001"),  # TODO: 从数据源中提取
            side=OrderSide.BUY,
            quantity=size or 100,
            price=price,
            order_type=OrderType.LIMIT if price else OrderType.MARKET,
        )
        self._pending.append(intent)
        return intent

    def sell(
        self,
        owner: Any = None,
        data: Any = None,
        size: int | None = None,
        price: float | None = None,
        **kwargs: Any,
    ) -> Any:
        """Backtrader 兼容的 sell()。将 ZyTrader OrderIntent 加入队列。"""
        from .types import OrderIntent, OrderSide, OrderType, Symbol

        intent = OrderIntent(
            strategy_id=self._ctx.strategy_id,
            symbol=Symbol("000001"),  # TODO: 从数据源中提取
            side=OrderSide.SELL,
            quantity=size or 100,
            price=price,
            order_type=OrderType.LIMIT if price else OrderType.MARKET,
        )
        self._pending.append(intent)
        return intent
