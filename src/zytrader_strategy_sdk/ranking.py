"""
多因子股票排名。

翻译自 Java 的 FactorEngine 排名逻辑：
- 将每个因子标准化为 z-score
- 计算加权综合得分
- 返回前 N 只股票

Java 参考：FactorEngine.java，PortfolioContext.rankBy()
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np

from .types import FactorWeight, Symbol


@dataclass
class RankResult:
    """多因子排名的结果。"""
    symbols: list[Symbol]
    scores: np.ndarray          # 综合得分，形状 (N,)，降序排列
    factor_scores: dict[str, np.ndarray]  # 每个因子的 z-score


def normalize_zscore(values: np.ndarray) -> np.ndarray:
    """
    标准化为 z-score：(x - 均值) / 标准差。
    安全处理 NaN：NaN 输入返回 0，在 ±3 sigma 处截断。
    """
    finite = np.isfinite(values)
    if not finite.any():
        return np.zeros_like(values)

    mean = np.mean(values[finite])
    std = np.std(values[finite])
    if std == 0:
        return np.zeros_like(values)

    result = np.where(finite, (values - mean) / std, 0.0)
    return np.clip(result, -3.0, 3.0)


def normalize_percentile(values: np.ndarray) -> np.ndarray:
    """
    标准化为百分位排名 [0, 1]。原始值越高 = 百分位越高。
    NaN 值取 0.5（中性）。
    """
    result = np.full_like(values, 0.5, dtype=np.float64)
    finite = np.isfinite(values)
    if not finite.any():
        return result

    finite_vals = values[finite]
    # 排名（1 = 最小，N = 最大），然后除以 N
    from scipy.stats import rankdata
    ranks = rankdata(finite_vals)
    result[finite] = ranks / len(finite_vals)
    return result


def rank_by(
    factor_values: dict[str, dict[Symbol, float]],
    weights: list[FactorWeight],
    top_n: int = 50,
    method: str = "zscore",
) -> RankResult:
    """
    使用可配置权重的多因子排名。

    Args:
        factor_values: {因子名称: {股票代码: 值}}
        weights: 因子权重，正数 = 越高越好
        top_n: 返回前 N 只股票
        method: "zscore" 或 "percentile" 标准化方法

    Returns:
        包含排序后股票和得分的 RankResult。

    Java 等价：PortfolioContext.rankBy(List<FactorWeight>, int topN)
    """
    # 收集至少有一个因子值的所有股票
    all_symbols: set[Symbol] = set()
    for fv in factor_values.values():
        all_symbols.update(fv.keys())

    if not all_symbols:
        return RankResult(symbols=[], scores=np.array([]), factor_scores={})

    symbols = sorted(all_symbols, key=lambda s: s.code)
    n = len(symbols)
    symbol_to_idx = {s: i for i, s in enumerate(symbols)}

    # 构建因子矩阵：(因子数量, 股票数量)
    factor_names = [w.name for w in weights]
    factor_matrix = np.full((len(weights), n), np.nan, dtype=np.float64)

    for fi, fw in enumerate(weights):
        vals = factor_values.get(fw.name, {})
        for sym, val in vals.items():
            if sym in symbol_to_idx:
                factor_matrix[fi, symbol_to_idx[sym]] = val

    # 对每个因子进行标准化
    normalizer = normalize_zscore if method == "zscore" else normalize_percentile
    normalized = np.zeros_like(factor_matrix)
    factor_scores: dict[str, np.ndarray] = {}

    for fi, fw in enumerate(weights):
        nz = normalizer(factor_matrix[fi])
        normalized[fi] = nz
        factor_scores[fw.name] = nz

    # 加权综合得分：sum(权重_i * zscore_i)
    weight_array = np.array([[w.weight] for w in weights])  # (因子数量, 1)
    composite = np.sum(normalized * weight_array, axis=0)  # (股票数量,)

    # 降序排列
    sort_idx = np.argsort(composite)[::-1]
    top_idx = sort_idx[:top_n]

    return RankResult(
        symbols=[symbols[i] for i in top_idx],
        scores=composite[top_idx],
        factor_scores={k: v[top_idx] for k, v in factor_scores.items()},
    )
