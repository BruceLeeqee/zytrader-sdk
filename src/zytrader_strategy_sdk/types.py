"""
ZyTrader 策略 SDK 的纯领域类型。

零框架依赖。这些类型镜像并扩展了 zyback 中 Java 领域对象
（PortfolioContext、Position、PendingOrder 等），
但被设计为纯 Python dataclass 以获得最大的可移植性。
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum, auto
from typing import Any


# ── 基础原语 ──────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Symbol:
    """A 股股票代码，例如 '000001'（平安银行）或 '600519'（贵州茅台）。"""
    code: str  # 6 位数字字符串，不含交易所前缀

    def __post_init__(self) -> None:
        if len(self.code) != 6 or not self.code.isdigit():
            raise ValueError(f"无效的股票代码: {self.code}")


@dataclass(frozen=True, slots=True)
class Price:
    """十进制安全的价格。内部以分（fen）表示以避免浮点数漂移。"""
    fen: int  # 以分为单位的价格，例如 12.34 → 1234

    @classmethod
    def from_yuan(cls, yuan: float) -> "Price":
        return cls(round(yuan * 100))

    @property
    def yuan(self) -> float:
        return self.fen / 100.0

    def __float__(self) -> float:
        return self.yuan


@dataclass(frozen=True, slots=True)
class Volume:
    """以股为单位的成交量。"""
    shares: int  # A 股必须是 100 的整数倍

    def __post_init__(self) -> None:
        if self.shares % 100 != 0:
            raise ValueError(f"成交量必须是 100 的整数倍，当前为 {self.shares}")


# ── OHLCV Bar ─────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Bar:
    """单只股票在单个时间戳上的 OHLCV Bar 数据。"""
    symbol: Symbol
    timestamp: datetime
    period: str  # "1d" | "1m" | "5m" | "15m" | "60m" | "tick"
    open: float
    high: float
    low: float
    close: float
    volume: int    # 股数
    amount: float  # 元

    pre_close: float | None = None  # 前收盘价（用于计算涨跌停）

    # 派生字段（构造时计算）
    change_pct: float | None = None  # (收盘价 - 前收盘价) / 前收盘价
    turnover_rate: float | None = None

    def __post_init__(self) -> None:
        if self.pre_close is not None and self.change_pct is None:
            object.__setattr__(
                self, "change_pct",
                (self.close - self.pre_close) / self.pre_close if self.pre_close else 0.0,
            )


# ── 市场快照 ──────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class MarketSnapshot:
    """
    交易循环中单个时间戳上所有 Bar 的快照。
    这是引擎传递给 `strategy.on_bar(ctx, snapshot)` 的对象。

    等价于 Java 的 MarketDataView / 列式 MarketDataFrame 切片，
    但以可读的 Python 对象形式呈现。
    """
    timestamp: datetime
    bars: dict[Symbol, Bar] = field(default_factory=dict)

    # 便捷属性：供向量化策略使用的 numpy 数组
    close_array: Any | None = None   # np.ndarray[dtype=float32]，形状 (N,)
    open_array: Any | None = None    # np.ndarray[dtype=float32]，形状 (N,)
    symbol_array: Any | None = None  # np.ndarray[dtype=str]，形状 (N,)

    @property
    def symbols(self) -> list[Symbol]:
        return list(self.bars.keys())

    def get(self, symbol: Symbol) -> Bar | None:
        return self.bars.get(symbol)


# ── 订单与成交 ────────────────────────────────────────────────────────────────

class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"


class OrderStatus(Enum):
    PENDING = auto()     # 等待提交
    SUBMITTED = auto()   # 已发送至券商
    PARTIAL = auto()     # 部分成交
    FILLED = auto()      # 全部成交
    CANCELLED = auto()   # 用户撤单
    REJECTED = auto()    # 券商拒绝
    ERROR = auto()       # 系统错误


@dataclass(frozen=True, slots=True)
class OrderIntent:
    """
    策略声明买入/卖出意图。引擎验证后转换为真实订单。
    等价于 Java 的 PendingOrder POJO。
    """
    strategy_id: str
    symbol: Symbol
    side: OrderSide
    quantity: int    # 股数
    price: float | None = None  # None 表示市价单
    order_type: OrderType = OrderType.MARKET

    # 可选元数据，用于追踪溯源
    reason: str = ""
    idempotency_key: str = ""

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError(f"OrderIntent 数量必须为正数: {self.quantity}")
        if self.quantity % 100 != 0:
            raise ValueError(f"OrderIntent 数量必须是 100 的整数倍: {self.quantity}")


@dataclass
class Order:
    """带券商分配 ID 的具体订单。等价于 Java 的 OrderEvent。"""
    order_id: str
    intent: OrderIntent
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: int = 0
    filled_avg_price: float = 0.0
    submitted_at: datetime | None = None
    filled_at: datetime | None = None
    error_message: str = ""


@dataclass(frozen=True, slots=True)
class Trade:
    """已完成的成交记录。等价于 Java 的 TradeEvent。"""
    trade_id: str
    order_id: str
    symbol: Symbol
    side: OrderSide
    quantity: int
    price: float
    amount: float  # 数量 × 价格
    commission: float = 0.0
    stamp_tax: float = 0.0
    realized_pnl: float = 0.0   # 已实现盈亏（卖出时计算）
    trade_date: date | None = None
    timestamp: datetime | None = None


# ── 持仓与组合 ────────────────────────────────────────────────────────────────

@dataclass
class Position:
    """单只股票的当前持仓。"""
    symbol: Symbol
    quantity: int        # 当前持有股数
    avg_cost: float      # 加权平均成本每股
    market_value: float = 0.0   # 数量 × 当前价格
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0   # 该持仓的累计已实现盈亏

    @property
    def is_long(self) -> bool:
        return self.quantity > 0

    @property
    def is_flat(self) -> bool:
        return self.quantity == 0


@dataclass
class PortfolioSnapshot:
    """每日标量快照。8 个字段，等价于 Java 的 DailySnapshot。"""
    date: date
    cash: float
    market_value: float
    total_value: float    # 现金 + 市值
    nav: float            # NAV（净值）
    daily_return: float   # (NAV - 前日 NAV) / 前日 NAV
    cumulative_return: float
    drawdown: float       # (NAV - 峰值 NAV) / 峰值 NAV


# ── 因子与排名 ────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class FactorWeight:
    """用于多因子排名的单个因子及其权重。"""
    name: str       # 例如 "ma5", "rsi14", "roe"
    weight: float   # 正数 = 越高越好，负数 = 越低越好

    def __post_init__(self) -> None:
        if abs(self.weight) > 1.0:
            raise ValueError(f"FactorWeight 必须在 [-1, 1] 范围内: {self.weight}")


# ── 回测配置与结果 ────────────────────────────────────────────────────────────

@dataclass
class BacktestConfig:
    """回测运行的配置。"""
    strategy_id: str
    symbols: list[Symbol] = field(default_factory=list)
    start_date: date | None = None
    end_date: date | None = None
    initial_cash: float = 1_000_000.0
    period: str = "1d"  # "1d" | "1m" | "tick"
    commission_rate: float = 0.0003  # 万三
    stamp_tax_rate: float = 0.001    # 千一（仅卖出）
    slippage: float = 0.0            # 滑点（分）
    benchmark: str = "000300"        # Alpha/Beta 计算的基准指数


@dataclass
class PerformanceMetrics:
    """向量化绩效指标输出。等价于 Java 的 MetricsCalculator。"""
    total_return: float = 0.0
    annualized_return: float = 0.0
    annual_volatility: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    max_drawdown: float = 0.0
    var_95: float = 0.0       # 95% 置信度日 VaR
    win_rate: float = 0.0
    profit_loss_ratio: float = 0.0  # 平均盈利 / 平均亏损
    total_trades: int = 0
    alpha: float | None = None
    beta: float | None = None
    risk_free_rate: float = 0.03   # 默认 3%


@dataclass
class BacktestResult:
    """完整的回测输出。"""
    config: BacktestConfig
    metrics: PerformanceMetrics = field(default_factory=PerformanceMetrics)
    snapshots: list[PortfolioSnapshot] = field(default_factory=list)
    trades: list[Trade] = field(default_factory=list)
    run_id: str = ""
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None
