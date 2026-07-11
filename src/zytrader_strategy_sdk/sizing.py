"""
仓位计算器。

翻译自 Java 的 PortfolioContext.calcPositionSize() 逻辑。
所有计算遵循 A 股约束（每手 100 股，T+1）。
"""

import math


def calc_position_size(
    cash: float,
    price: float,
    portfolio_ratio: float = 0.1,
    max_single_stock_ratio: float = 0.2,
    min_lot: int = 100,
) -> int:
    """
    按 A 股规则计算仓位大小（以股为单位，100 的整数倍）。

    Args:
        cash: 可用现金（元）
        price: 当前每股价格（元）
        portfolio_ratio: 期望占总组合的配置比例（默认 10%）
        max_single_stock_ratio: 单只股票配置上限（默认 20%）
        min_lot: 最小交易单位（A 股为 100）

    Returns:
        应买入的股数，向下取整到 100 的整数倍。
        如果现金不足以购买至少 1 手则返回 0。

    Java 等价：PortfolioContext.calcPositionSize(...)
    """
    if cash <= 0 or price <= 0:
        return 0

    # 按组合比例计算
    target_amount = cash * portfolio_ratio
    shares_by_ratio = int(target_amount / price)

    # 按单只股票上限限制
    max_amount = cash * max_single_stock_ratio
    shares_by_cap = int(max_amount / price)

    shares = min(shares_by_ratio, shares_by_cap)

    # 向下取整到交易单位
    lots = shares // min_lot
    return lots * min_lot


def calc_equal_weight_shares(
    cash: float,
    prices: dict[str, float],
    min_lot: int = 100,
) -> dict[str, int]:
    """
    对一篮子股票进行等权仓位计算。

    Args:
        cash: 总可用现金
        prices: {股票代码: 当前价格}
        min_lot: 最小交易单位

    Returns:
        {股票代码: 应买股数}
    """
    n = len(prices)
    if n == 0:
        return {}

    per_stock_cash = cash / n
    result: dict[str, int] = {}

    for symbol, price in prices.items():
        shares = int(per_stock_cash / price)
        lots = shares // min_lot
        result[symbol] = lots * min_lot

    return result


def calc_kelly_fraction(
    win_rate: float,
    avg_win: float,
    avg_loss: float,
    max_fraction: float = 0.25,
) -> float:
    """
    凯利公式（Kelly Criterion）仓位计算。

    公式：f = 胜率 - (1 - 胜率) / (平均盈利 / abs(平均亏损))
    上限为 max_fraction 以进行风险管理。

    Args:
        win_rate: 盈利交易的概率（0-1）
        avg_win: 每笔盈利交易的平均利润（元）
        avg_loss: 每笔亏损交易的平均亏损（元，正数）
        max_fraction: 凯利比例上限（默认 25%）

    Returns:
        建议每笔交易风险的组合比例。
    """
    if avg_loss <= 0:
        return max_fraction

    win_loss_ratio = avg_win / avg_loss
    if win_loss_ratio <= 0:
        return 0.0

    kelly = win_rate - (1.0 - win_rate) / win_loss_ratio

    # 使用半凯利以增加安全性
    kelly = kelly * 0.5

    return max(0.0, min(kelly, max_fraction))


def calc_risk_based_size(
    cash: float,
    price: float,
    stop_loss_pct: float,
    max_risk_per_trade: float = 0.02,
    min_lot: int = 100,
) -> int:
    """
    基于风险的仓位计算：使得止损触发时亏损 ≤ 每笔交易最大风险。

    Args:
        cash: 组合总价值
        price: 入场价格
        stop_loss_pct: 止损百分比（例如 0.08 = 8%）
        max_risk_per_trade: 每笔交易最大组合亏损比例（例如 0.02 = 2%）
        min_lot: 最小交易单位

    Returns:
        应买入的股数。
    """
    if stop_loss_pct <= 0 or price <= 0:
        return 0

    max_loss_amount = cash * max_risk_per_trade
    loss_per_share = price * stop_loss_pct

    shares = int(max_loss_amount / loss_per_share)
    lots = shares // min_lot
    return lots * min_lot
