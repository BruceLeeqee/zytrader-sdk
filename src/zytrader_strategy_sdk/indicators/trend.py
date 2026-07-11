"""趋势类指标：SMA（简单移动平均）、EMA（指数移动平均）、WMA（加权移动平均）。"""

import numpy as np
from numpy.typing import NDArray
from typing import Union

ArrayLike = Union[float, NDArray[np.float64]]


def sma(data: ArrayLike, period: int) -> ArrayLike:
    """
    简单移动平均（Simple Moving Average）。

    Java 等价：IndicatorCalculator.sma(double[] closes, int period)
    """
    if isinstance(data, np.ndarray):
        if len(data) < period:
            return np.full_like(data, np.nan, dtype=np.float64)
        result = np.full_like(data, np.nan, dtype=np.float64)
        cumsum = np.cumsum(np.insert(data.astype(np.float64), 0, 0))
        result[period - 1:] = (cumsum[period:] - cumsum[:-period]) / period
        return result
    return data


def ema(data: ArrayLike, period: int) -> ArrayLike:
    """
    指数移动平均（Exponential Moving Average）。

    公式：EMA_t = α * price_t + (1-α) * EMA_{t-1}，α = 2/(period+1)

    Java 等价：IndicatorCalculator.ema(double[] closes, int period)
    """
    if isinstance(data, np.ndarray):
        if len(data) < period:
            return np.full_like(data, np.nan, dtype=np.float64)
        result = np.full_like(data, np.nan, dtype=np.float64)
        alpha = 2.0 / (period + 1.0)
        result[period - 1] = np.mean(data[:period])
        for i in range(period, len(data)):
            result[i] = alpha * data[i] + (1.0 - alpha) * result[i - 1]
        return result
    return data


def wma(data: ArrayLike, period: int) -> ArrayLike:
    """
    加权移动平均（Weighted Moving Average，线性权重，最近的数据权重最高）。

    Java 等价：IndicatorCalculator.wma(double[] closes, int period)
    """
    if isinstance(data, np.ndarray):
        if len(data) < period:
            return np.full_like(data, np.nan, dtype=np.float64)
        result = np.full_like(data, np.nan, dtype=np.float64)
        weights = np.arange(1, period + 1, dtype=np.float64)
        weight_sum = weights.sum()
        for i in range(period - 1, len(data)):
            window = data[i - period + 1 : i + 1].astype(np.float64)
            result[i] = np.dot(window, weights) / weight_sum
        return result
    return data
