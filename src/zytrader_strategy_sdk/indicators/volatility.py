"""波动率指标：Bollinger Bands（布林带）、ATR（平均真实波幅）。"""

import numpy as np
from numpy.typing import NDArray
from typing import Union

from .trend import sma

ArrayLike = Union[float, NDArray[np.float64]]


def bollinger(
    data: ArrayLike,
    period: int = 20,
    num_std: float = 2.0,
) -> tuple[ArrayLike, ArrayLike, ArrayLike]:
    """
    布林带（Bollinger Bands）。

    返回 (中轨, 上轨, 下轨)。
    - 中轨 = SMA(period)
    - 上轨 = 中轨 + num_std * 滚动标准差(period)
    - 下轨 = 中轨 - num_std * 滚动标准差(period)

    Java 等价：IndicatorCalculator.bollinger(double[] closes, int period)
    """
    if isinstance(data, np.ndarray):
        middle = sma(data, period)
        if len(data) < period:
            return middle, middle, middle

        std_arr = np.full_like(data, np.nan, dtype=np.float64)
        for i in range(period - 1, len(data)):
            window = data[i - period + 1 : i + 1].astype(np.float64)
            std_arr[i] = np.std(window, ddof=0)

        upper = middle + num_std * std_arr
        lower = middle - num_std * std_arr
        return middle, upper, lower
    return data, data, data  # type: ignore[return-value]


def atr(
    high: NDArray[np.float64],
    low: NDArray[np.float64],
    close: NDArray[np.float64],
    period: int = 14,
) -> NDArray[np.float64]:
    """
    平均真实波幅（Average True Range，Wilder 平滑）。

    TR = max(最高价 - 最低价, |最高价 - 前收盘价|, |最低价 - 前收盘价|)
    ATR = TR 的 Wilder EMA（alpha = 1/period）

    Java 等价：IndicatorCalculator.atr(...)
    """
    n = len(high)
    if n < period + 1:
        return np.full(n, np.nan, dtype=np.float64)

    tr = np.zeros(n, dtype=np.float64)
    for i in range(1, n):
        tr[i] = max(
            high[i] - low[i],
            abs(high[i] - close[i - 1]),
            abs(low[i] - close[i - 1]),
        )

    result = np.full(n, np.nan, dtype=np.float64)
    result[period] = np.mean(tr[1 : period + 1])

    alpha = 1.0 / period
    for i in range(period + 1, n):
        result[i] = alpha * tr[i] + (1.0 - alpha) * result[i - 1]

    return result
