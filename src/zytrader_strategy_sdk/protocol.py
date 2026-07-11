"""
策略协议（Strategy Protocol）和策略上下文（StrategyContext）定义。

这是交易引擎与策略代码之间的契约。
任何满足这些协议的对象（函数、类、远程服务）都是有效的策略——
无需继承框架基类。

用简洁的接口替代了 Java 的 `Strategy` 抽象类（373 行）
和 `PortfolioContext`（1191 行）。
"""

from abc import abstractmethod
from typing import Any, Protocol, runtime_checkable

from .types import (
    Bar,
    BacktestConfig,
    FactorWeight,
    MarketSnapshot,
    OrderIntent,
    Position,
    PortfolioSnapshot,
    Symbol,
)


# ── 策略协议 ──────────────────────────────────────────────────────────────────

@runtime_checkable
class StrategyProtocol(Protocol):
    """
    策略生命周期协议。

    生命周期：
        on_start → [on_selection → on_bar]* → on_stop

    引擎调用顺序：
    - on_start() 在开始时调用一次
    - on_selection() 每个新的交易日调用（选股）
    - on_bar() 每个市场快照（OHLCV bar）调用一次
    - on_stop() 在结束时调用一次

    对于向量化策略，设置 `wants_vectorized: bool = True`，
    快照中会包含 numpy 数组。
    """

    @property
    def name(self) -> str:
        """人类可读的策略名称。"""
        ...

    @property
    def wants_vectorized(self) -> bool:
        """如果为 True，引擎在 MarketSnapshot 中传递 numpy 数组以支持零拷贝访问。"""
        return False

    @property
    def required_factors(self) -> list[str]:
        """此策略需要的因子名称。引擎仅预加载这些列。"""
        return []

    async def on_start(self, ctx: "StrategyContext") -> None:
        """在第一个 bar 之前调用一次。初始化状态，预热指标。"""
        ...

    async def on_selection(self, ctx: "StrategyContext") -> None:
        """
        每个新的交易日开始时调用。
        为当天的交易选择股票池。
        """
        ...

    async def on_bar(self, ctx: "StrategyContext", snapshot: MarketSnapshot) -> None:
        """
        每个市场快照（每个 bar/tick）调用一次。
        核心交易逻辑在此实现。
        """
        ...

    async def on_stop(self, ctx: "StrategyContext") -> None:
        """最后一个 bar 之后调用一次。清理，最终报告。"""
        ...


# ── 策略上下文 ────────────────────────────────────────────────────────────────

class StrategyContext(Protocol):
    """
    策略观察交易引擎的窗口。

    通过此上下文，策略可以：
    - 查询因子数据（MA、RSI、MACD 等）
    - 下达买入/卖出订单
    - 查询组合状态（持仓、现金、NAV（净值））
    - 排名和选择股票

    这是 Java PortfolioContext（1191 行）的 Python 等价物，
    精简为必要的协议。引擎提供具体实现。
    """

    # ── 身份标识 ──────────────────────────────────────────────────────────

    @property
    @abstractmethod
    def strategy_id(self) -> str: ...

    @property
    @abstractmethod
    def mode(self) -> str: ...  # "backtest" | "paper" | "live"

    # ── 订单下达 ──────────────────────────────────────────────────────────

    async def buy(
        self,
        symbol: Symbol,
        price: float,
        quantity: int,
        reason: str = "",
    ) -> OrderIntent | None:
        """
        下达买入订单。如果接受返回 OrderIntent，如果拒绝返回 None
        （例如触发了风控规则、现金不足）。
        """
        ...

    async def sell(
        self,
        symbol: Symbol,
        price: float,
        quantity: int,
        reason: str = "",
    ) -> OrderIntent | None:
        """下达卖出订单。"""
        ...

    async def sell_all(
        self,
        symbol: Symbol,
        price: float | None = None,
        reason: str = "",
    ) -> OrderIntent | None:
        """以市价卖出某只股票的全部持仓。"""
        ...

    async def buy_by_portfolio_ratio(
        self,
        symbol: Symbol,
        price: float,
        ratio: float,
        reason: str = "",
    ) -> OrderIntent | None:
        """
        按当前组合净值比例买入。
        例如 ratio=0.1 表示将组合净值的 10% 投资于该股票。
        """
        ...

    # ── 持仓查询 ──────────────────────────────────────────────────────────

    @property
    @abstractmethod
    def positions(self) -> dict[Symbol, Position]: ...

    def has_position(self, symbol: Symbol) -> bool: ...
    def get_position(self, symbol: Symbol) -> Position | None: ...

    # ── 账户查询 ──────────────────────────────────────────────────────────

    @property
    @abstractmethod
    def cash(self) -> float: ...

    @property
    @abstractmethod
    def total_value(self) -> float: ...

    @property
    @abstractmethod
    def nav(self) -> float: ...

    # ── 因子查询 ──────────────────────────────────────────────────────────

    def factor(self, symbol: Symbol, name: str, period: int | None = None) -> float:
        """
        查询某只股票的单个因子值。
        例如 ctx.factor(sym, "ma20") → 12.34
        """
        ...

    def batch_factor(
        self, symbols: list[Symbol], name: str, period: int | None = None,
    ) -> dict[Symbol, float]:
        """批量查询多只股票的某个因子值。"""
        ...

    def factor_array(self, symbols: list[Symbol], name: str) -> "Any":
        """
        返回给定股票列表的因子值 numpy 数组。
        用于向量化策略：零拷贝，形状 (N,)。
        """
        ...

    # ── 排名与选股 ────────────────────────────────────────────────────────

    def rank_by(
        self,
        universe: list[Symbol] | None = None,
        factors: list[FactorWeight] | None = None,
        top_n: int = 50,
    ) -> list[tuple[Symbol, float]]:
        """
        按加权多因子得分对股票排名，返回前 N 只。
        返回 (symbol, score) 列表，按得分降序排列。
        """
        ...

    def get_stock_pool(self, pool_name: str) -> list[Symbol]:
        """
        获取预定义的股票池。
        pool_name: "沪深300" | "中证500" | "创业板" | "all"
        """
        ...

    # ── 日历与时间 ────────────────────────────────────────────────────────

    @property
    @abstractmethod
    def current_date(self) -> "Any": ...  # date 对象

    @property
    @abstractmethod
    def prev_date(self) -> "Any | None": ...  # 前一个交易日

    def is_rebalance_day(self, frequency: str = "monthly") -> bool:
        """检查今天是否为调仓日。"""
        ...

    # ── 风控与仓位计算 ────────────────────────────────────────────────────

    def calc_position_size(
        self,
        price: float,
        portfolio_ratio: float = 0.1,
        max_single_stock_ratio: float = 0.2,
    ) -> int:
        """
        根据组合比例和风险限制计算仓位大小（以股为单位，100 的整数倍）。
        """
        ...

    @property
    @abstractmethod
    def max_drawdown(self) -> float: ...

    @property
    @abstractmethod
    def cumulative_return(self) -> float: ...
