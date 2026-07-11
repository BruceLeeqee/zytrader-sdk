"""动量类指标：RSI（相对强弱指数）、MACD（指数平滑异同移动平均线）、Stochastic（随机指标）。"""

import numpy as np
from numpy.typing import NDArray
from typing import Union

from .trend import ema, sma

ArrayLike = Union[float, NDArray[np.float64]]


def rsi(data: ArrayLike, period: int = 14) -> ArrayLike:
    """
    相对强弱指数（Relative Strength Index，Wilder 平滑）。

    公式：RSI = 100 - 100 / (1 + 平均涨幅 / 平均跌幅)

    Java 等价：IndicatorCalculator.rsi(double[] closes, int period)
    """
    if isinstance(data, np.ndarray):
        if len(data) < period + 1:
            return np.full_like(data, np.nan, dtype=np.float64)

        result = np.full_like(data, np.nan, dtype=np.float64)
        deltas = np.diff(data.astype(np.float64))

        gains = np.where(deltas > 0, deltas, 0.0)
        losses = np.where(deltas < 0, -deltas, 0.0)

        avg_gain = np.mean(gains[:period])
        avg_loss = np.mean(losses[:period])

        def _compute_rs(_gain: float, _loss: float) -> float:
            if _loss == 0.0:
                return float('inf')
            return _gain / _loss

        rs = _compute_rs(avg_gain, avg_loss)
        result[period] = 100.0 if np.isinf(rs) else 100.0 - 100.0 / (1.0 + rs)

        for i in range(period + 1, len(data)):
            avg_gain = (avg_gain * (period - 1) + gains[i - 1]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i - 1]) / period
            rs = _compute_rs(avg_gain, avg_loss)
            result[i] = 100.0 if np.isinf(rs) else 100.0 - 100.0 / (1.0 + rs)

        return result
    return data


def macd(
    data: ArrayLike,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[ArrayLike, ArrayLike, ArrayLike]:
    """
    MACD（指数平滑异同移动平均线，Moving Average Convergence Divergence）。

    返回 (MACD 线, 信号线, 柱状图)。
    - MACD 线 = EMA(快线) - EMA(慢线)
    - 信号线 = EMA(MACD 线, signal)
    - 柱状图 = MACD 线 - 信号线

    Java 等价：IndicatorCalculator.macd(double[] closes)
    """
    if isinstance(data, np.ndarray):
        ema_fast = ema(data, fast)
        ema_slow = ema(data, slow)
        macd_line = ema_fast - ema_slow
        signal_line = ema(macd_line, signal)
        histogram = macd_line - signal_line
        return macd_line, signal_line, histogram
    return data, data, 0.0  # type: ignore[return-value]


def stochastic(
    high: NDArray[np.float64],
    low: NDArray[np.float64],
    close: NDArray[np.float64],
    k_period: int = 14,
    d_period: int = 3,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """
    随机振荡器（Stochastic Oscillator）%K 和 %D。

    %K = (收盘价 - 最低价) / (最高价 - 最低价) * 100
    %D = SMA(%K, d_period)

    Java 等价：IndicatorCalculator.stochastic(...)
    """
    n = len(close)
    k_result = np.full(n, np.nan, dtype=np.float64)

    for i in range(k_period - 1, n):
        window_high = high[i - k_period + 1 : i + 1]
        window_low = low[i - k_period + 1 : i + 1]
        hh = np.max(window_high)
        ll = np.min(window_low)
        if hh != ll:
            k_result[i] = (close[i] - ll) / (hh - ll) * 100.0
        else:
            k_result[i] = 50.0

    d_result = sma(k_result, d_period)
    return k_result, d_result
