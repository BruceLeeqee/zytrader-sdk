"""numpy 数组的交叉检测工具。"""

import numpy as np
from numpy.typing import NDArray


def cross_above(line1: NDArray[np.float64], line2: NDArray[np.float64]) -> NDArray[np.bool_]:
    """
    检测 line1 向上穿越 line2 的位置。
    在发生金叉的 bar 处为 True。

    示例：
        cross_above(ma5, ma20) → 快线上穿慢线的位置为 True。
    """
    prev1 = np.roll(line1, 1)
    prev2 = np.roll(line2, 1)
    prev1[0] = np.nan
    prev2[0] = np.nan
    return (prev1 <= prev2) & (line1 > line2)


def cross_below(line1: NDArray[np.float64], line2: NDArray[np.float64]) -> NDArray[np.bool_]:
    """
    检测 line1 向下穿越 line2 的位置。
    在发生死叉的 bar 处为 True。

    示例：
        cross_below(ma5, ma20) → 快线下穿慢线的位置为 True。
    """
    prev1 = np.roll(line1, 1)
    prev2 = np.roll(line2, 1)
    prev1[0] = np.nan
    prev2[0] = np.nan
    return (prev1 >= prev2) & (line1 < line2)
