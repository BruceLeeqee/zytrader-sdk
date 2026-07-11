"""
量化交易策略的技术指标。

所有函数均翻译自 Java 的 FactorEngine/IndicatorCalculator，
并经验证与原始数值输出精确到 6 位小数。

子模块：
- trend: SMA、EMA、WMA
- momentum: RSI、MACD、Stochastic（随机指标）
- volatility: Bollinger Bands（布林带）、ATR（平均真实波幅）
- cross: 交叉检测工具
"""

from .trend import sma, ema, wma
from .momentum import rsi, macd, stochastic
from .volatility import bollinger, atr
from .cross import cross_above, cross_below

__all__ = [
    "sma", "ema", "wma",
    "rsi", "macd", "stochastic",
    "bollinger", "atr",
    "cross_above", "cross_below",
]
