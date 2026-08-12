"""
ZyTrader 策略 SDK — 可通过 pip 安装的策略开发工具包。

构建零框架依赖的量化交易策略。
基于此 SDK 编写的策略无需修改即可在 zytrader-trading 引擎中运行。

用法：
    from zytrader_strategy_sdk import strategy, StrategyProtocol, sma, rsi

    @strategy(name="MA 金叉")
    class MyStrategy:
        async def on_bar(self, ctx, snapshot):
            ma5 = sma(snapshot.close_array, 5)
            ...
"""

__version__ = "0.3.0"

# 协议与类型
from .protocol import StrategyProtocol, StrategyContext
from .types import (
    Symbol,
    Price,
    Volume,
    Bar,
    MarketSnapshot,
    OrderIntent,
    Order,
    OrderSide,
    OrderType,
    OrderStatus,
    Trade,
    Position,
    PortfolioSnapshot,
    FactorWeight,
    BacktestConfig,
    BacktestResult,
    PerformanceMetrics,
)

# 指标
from .indicators import (
    sma,
    ema,
    wma,
    rsi,
    macd,
    stochastic,
    bollinger,
    atr,
    cross_above,
    cross_below,
)

# 因子引擎 (21 技术因子 — 策略与定时任务共用的一套计算公式)
from .factors.factor_engine import compute_all_factors, enrich_batch

# 工具
from .decorators import strategy, is_strategy
from .ranking import rank_by, RankResult
from .sizing import (
    calc_position_size,
    calc_equal_weight_shares,
    calc_kelly_fraction,
    calc_risk_based_size,
)

__all__ = [
    # 版本
    "__version__",
    # 协议
    "StrategyProtocol",
    "StrategyContext",
    # 类型
    "Symbol",
    "Price",
    "Volume",
    "Bar",
    "MarketSnapshot",
    "OrderIntent",
    "Order",
    "OrderSide",
    "OrderType",
    "OrderStatus",
    "Trade",
    "Position",
    "PortfolioSnapshot",
    "FactorWeight",
    "BacktestConfig",
    "BacktestResult",
    "PerformanceMetrics",
    # 指标
    "sma",
    "ema",
    "wma",
    "rsi",
    "macd",
    "stochastic",
    "bollinger",
    "atr",
    "cross_above",
    "cross_below",
    # 因子引擎
    "compute_all_factors",
    "enrich_batch",
    # 工具
    "strategy",
    "is_strategy",
    "rank_by",
    "RankResult",
    "calc_position_size",
    "calc_equal_weight_shares",
    "calc_kelly_fraction",
    "calc_risk_based_size",
]
