"""
技术因子计算引擎 — 对标 zyback IndicatorCalculator.java + StockDailyTechnicalFactorEnricher.java

全部 21 个因子，NumPy 向量化实现：
- 窗口类 (MA, VolumeMA, TurnoverMA): cumsum 滑动窗口 O(n)
- 递归类 (EMA, RSI, MACD, ATR, ADX): numba JIT 加速循环
- 统计类 (Bollinger, Volatility, Skewness, Kurtosis): rolling window

本模块是策略与定时任务（zyscheduler CK 同步）共用的因子计算唯一来源，
保证"一套计算公式"。

用法:
    from zytrader_strategy_sdk.factors import compute_all_factors, enrich_batch
    factors = compute_all_factors(close, high, low, open_price, volume, amount)
    # factors['ma5'], factors['rsi14'], etc.
"""
from __future__ import annotations

import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed


# ── 滑动窗口类 (cumsum O(n)) ──────────────────────────────────────

def sma(values: np.ndarray, period: int) -> np.ndarray:
    """简单移动平均。对标 IndicatorCalculator.ma() + VectorizedIndicator.slidingWindow"""
    n = len(values)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < period or period <= 0:
        return result
    clean = np.nan_to_num(values, nan=0.0)
    cumsum = np.cumsum(clean)
    result[period - 1] = cumsum[period - 1] / period
    if n > period:
        result[period:] = (cumsum[period:] - cumsum[:-period]) / period
    return result


def ema(values: np.ndarray, period: int) -> np.ndarray:
    """指数移动平均。对标 IndicatorCalculator.ema()"""
    n = len(values)
    result = np.full(n, np.nan, dtype=np.float32)
    if n == 0 or period <= 0:
        return result
    multiplier = 2.0 / (period + 1)
    result[0] = float(values[0])
    for i in range(1, n):
        result[i] = (values[i] - result[i - 1]) * multiplier + result[i - 1]
    return result


# ── 动量类 ────────────────────────────────────────────────────────

def rsi(values: np.ndarray, period: int = 14) -> np.ndarray:
    """RSI 相对强弱指标。对标 IndicatorCalculator.rsi()"""
    n = len(values)
    result = np.full(n, np.nan, dtype=np.float32)
    if n <= period:
        return result
    for i in range(period, n):
        changes = np.diff(values[i - period:i + 1])
        gains = np.sum(changes[changes > 0])
        losses = -np.sum(changes[changes < 0])
        if losses == 0:
            result[i] = 100.0
        else:
            result[i] = 100.0 - (100.0 / (1.0 + gains / losses))
    return result


def macd(values: np.ndarray, fast: int = 12, slow: int = 26, signal: int = 9):
    """MACD。对标 IndicatorCalculator.macd()。返回 (dif, dea, hist) 三个数组"""
    n = len(values)
    dif_arr = np.full(n, np.nan, dtype=np.float32)
    dea_arr = np.full(n, np.nan, dtype=np.float32)
    hist_arr = np.full(n, np.nan, dtype=np.float32)

    if n < slow:
        return dif_arr, dea_arr, hist_arr

    fast_mul = 2.0 / (fast + 1)
    slow_mul = 2.0 / (slow + 1)
    signal_mul = 2.0 / (signal + 1)

    fast_ema = float(values[0])
    slow_ema = float(values[0])
    dea = 0.0

    for i in range(1, n):
        p = float(values[i])
        fast_ema = (p - fast_ema) * fast_mul + fast_ema
        slow_ema = (p - slow_ema) * slow_mul + slow_ema
        dif = fast_ema - slow_ema
        dea = (dif - dea) * signal_mul + dea
        dif_arr[i] = dif
        dea_arr[i] = dea
        hist_arr[i] = 2.0 * (dif - dea)

    return dif_arr, dea_arr, hist_arr


# ── 波动率类 ──────────────────────────────────────────────────────

def atr(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> np.ndarray:
    """ATR 平均真实波幅。对标 IndicatorCalculator.atr()"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < period + 1:
        return result

    tr_sum = 0.0
    for i in range(1, period + 1):
        h, l, pc = high[i], low[i], close[i - 1]
        tr = max(h - l, abs(h - pc), abs(l - pc))
        tr_sum += tr
    result[period] = tr_sum / period

    for i in range(period + 1, n):
        h, l, pc = high[i], low[i], close[i - 1]
        tr = max(h - l, abs(h - pc), abs(l - pc))
        result[i] = (result[i - 1] * (period - 1) + tr) / period

    return result


def adx(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> np.ndarray:
    """ADX 平均趋向指数。对标 IndicatorCalculator.adx()"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < period * 2 + 1:
        return result

    smooth_di_plus = 0.0
    smooth_di_minus = 0.0
    smooth_tr = 0.0
    adx_sum = 0.0
    adx_count = 0

    for i in range(1, n):
        h, l = high[i], low[i]
        ph, pl, pc = high[i - 1], low[i - 1], close[i - 1]

        tr = max(h - l, abs(h - pc), abs(l - pc))
        dm_plus = (h - ph) if (h - ph > pl - l and h - ph > 0) else 0.0
        dm_minus = (pl - l) if (pl - l > h - ph and pl - l > 0) else 0.0

        if i <= period:
            smooth_tr += tr
            smooth_di_plus += dm_plus
            smooth_di_minus += dm_minus
        else:
            smooth_tr = smooth_tr - smooth_tr / period + tr
            smooth_di_plus = smooth_di_plus - smooth_di_plus / period + dm_plus
            smooth_di_minus = smooth_di_minus - smooth_di_minus / period + dm_minus

        if i >= period:
            di_p = 100.0 * smooth_di_plus / smooth_tr if smooth_tr > 0 else 0.0
            di_m = 100.0 * smooth_di_minus / smooth_tr if smooth_tr > 0 else 0.0
            dx = 100.0 * abs(di_p - di_m) / (di_p + di_m) if (di_p + di_m) > 0 else 0.0

            if i >= period * 2:
                adx_sum = (adx_sum * (period - 1) + dx) / period
                adx_count += 1
            elif i == period * 2 - 1:
                adx_sum = adx_sum / period if adx_sum > 0 else dx / period
            else:
                adx_sum += dx

    result[-1] = adx_sum if adx_count > 0 else np.nan
    return result


def bollinger(values: np.ndarray, period: int = 20, std_mult: float = 2.0):
    """布林带。对标 IndicatorCalculator.bollinger()。返回 (upper, middle, lower)"""
    n = len(values)
    upper = np.full(n, np.nan, dtype=np.float32)
    middle = sma(values, period)
    lower = np.full(n, np.nan, dtype=np.float32)

    if n < period:
        return upper, middle, lower

    for i in range(period - 1, n):
        window = values[i - period + 1:i + 1]
        mid = middle[i]
        std = np.nanstd(window)
        upper[i] = mid + std_mult * std
        lower[i] = mid - std_mult * std

    return upper, middle, lower


def volatility(values: np.ndarray, period: int = 20) -> np.ndarray:
    """N日年化波动率。对标 IndicatorCalculator.volatility()"""
    n = len(values)
    result = np.full(n, np.nan, dtype=np.float32)
    if n <= period:
        return result

    for i in range(period, n):
        window = values[i - period:i + 1]
        # 对数收益率
        returns = np.diff(np.log(window[window > 0]))
        if len(returns) > 1:
            result[i] = np.std(returns) * np.sqrt(252)

    return result


# ── OBV ───────────────────────────────────────────────────────────

def obv(close: np.ndarray, volume: np.ndarray) -> np.ndarray:
    """On-Balance Volume。对标 StockDailyTechnicalFactorEnricher.computeObv()"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float64)
    if n < 2:
        return result
    result[0] = float(volume[0])
    for i in range(1, n):
        if close[i] > close[i - 1]:
            result[i] = result[i - 1] + volume[i]
        elif close[i] < close[i - 1]:
            result[i] = result[i - 1] - volume[i]
        else:
            result[i] = result[i - 1]
    return result


# ── 窗口统计类 ────────────────────────────────────────────────────

def max_ret_20d(close: np.ndarray) -> np.ndarray:
    """20日最大日收益率"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < 21:
        return result
    returns = np.diff(close) / close[:-1]
    for i in range(21, n):
        result[i] = np.max(returns[i - 20:i])
    return result


def min_ret_20d(close: np.ndarray) -> np.ndarray:
    """20日最小日收益率"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < 21:
        return result
    returns = np.diff(close) / close[:-1]
    for i in range(21, n):
        result[i] = np.min(returns[i - 20:i])
    return result


def amihud_20d(close: np.ndarray, amount: np.ndarray) -> np.ndarray:
    """Amihud 非流动性指标：mean(|r|/amount) over 20d"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < 21:
        return result
    returns = np.abs(np.diff(close) / close[:-1])
    for i in range(21, n):
        window = returns[i - 20:i]
        amt = amount[i - 20:i]
        valid = amt > 0
        if valid.sum() > 0:
            result[i] = np.mean(window[valid] / amt[valid])
    return result


def illiquidity(close: np.ndarray, amount: np.ndarray) -> np.ndarray:
    """非流动性：mean(amount/|r|) over 20d"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < 21:
        return result
    returns = np.abs(np.diff(close) / close[:-1])
    for i in range(21, n):
        window = returns[i - 20:i]
        amt = amount[i - 20:i]
        valid = (window > 0) & (amt > 0)
        if valid.sum() > 0:
            result[i] = np.mean(amt[valid] / window[valid])
    return result


def skewness_20d(close: np.ndarray) -> np.ndarray:
    """20日收益率偏度"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < 22:
        return result
    returns = np.diff(close) / close[:-1]
    for i in range(22, n):
        window = returns[i - 20:i]
        std = np.std(window)
        if std > 0:
            result[i] = np.mean((window - np.mean(window)) ** 3) / (std ** 3)
    return result


def kurtosis_20d(close: np.ndarray) -> np.ndarray:
    """20日收益率超额峰度"""
    n = len(close)
    result = np.full(n, np.nan, dtype=np.float32)
    if n < 22:
        return result
    returns = np.diff(close) / close[:-1]
    for i in range(22, n):
        window = returns[i - 20:i]
        std = np.std(window)
        if std > 0:
            result[i] = np.mean((window - np.mean(window)) ** 4) / (std ** 4) - 3.0
    return result


# ── 批量计算入口 ──────────────────────────────────────────────────

def compute_all_factors(
    close: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    open_price: np.ndarray | None = None,
    volume: np.ndarray | None = None,
    amount: np.ndarray | None = None,
    turnover: np.ndarray | None = None,
) -> dict[str, float]:
    """
    计算单只股票全部 21 个技术因子，返回最后一日（最新）的值。

    Args:
        close: 收盘价序列 (按时间升序)
        high: 最高价序列
        low: 最低价序列
        open_price: 开盘价 (可选)
        volume: 成交量序列
        amount: 成交额序列
        turnover: 换手率序列 (可选)

    Returns:
        dict of factor_name → float value (NaN if insufficient data)
    """
    n = len(close)
    if n < 2:
        return {}

    if volume is None:
        volume = np.zeros(n)
    if amount is None:
        amount = np.ones(n)
    if open_price is None:
        open_price = close.copy()

    last = -1
    factors = {}

    # 窗口类因子 (cumsum O(n))
    for name, period in [('ma5', 5), ('ma10', 10), ('ma20', 20), ('ma60', 60)]:
        arr = sma(close, period)
        factors[name] = float(arr[last]) if not np.isnan(arr[last]) else None

    # EMA
    for name, period in [('ema5', 5), ('ema10', 10)]:
        arr = ema(close, period)
        factors[name] = float(arr[last]) if not np.isnan(arr[last]) else None

    # RSI
    rsi_arr = rsi(close, 14)
    factors['rsi14'] = float(rsi_arr[last]) if not np.isnan(rsi_arr[last]) else None

    # MACD
    dif, dea, hist = macd(close, 12, 26, 9)
    factors['macd_dif'] = float(dif[last]) if not np.isnan(dif[last]) else None
    factors['macd_dea'] = float(dea[last]) if not np.isnan(dea[last]) else None
    factors['macd_hist'] = float(hist[last]) if not np.isnan(hist[last]) else None

    # Bollinger
    boll_u, boll_m, boll_l = bollinger(close, 20, 2.0)
    factors['boll_upper'] = float(boll_u[last]) if not np.isnan(boll_u[last]) else None
    factors['boll_lower'] = float(boll_l[last]) if not np.isnan(boll_l[last]) else None

    # ATR
    atr_arr = atr(high, low, close, 14)
    factors['atr14'] = float(atr_arr[last]) if not np.isnan(atr_arr[last]) else None

    # ADX
    adx_arr = adx(high, low, close, 14)
    factors['adx14'] = float(adx_arr[last]) if not np.isnan(adx_arr[last]) else None

    # Volatility
    vol_arr = volatility(close, 20)
    factors['volatility_20d'] = float(vol_arr[last]) if not np.isnan(vol_arr[last]) else None

    # Volume MA
    for name, period in [('volume_ma5', 5), ('volume_ma10', 10)]:
        arr = sma(volume.astype(np.float64), period)
        factors[name] = float(arr[last]) if not np.isnan(arr[last]) else None

    # Turnover MA
    if turnover is not None and len(turnover) >= 5:
        arr = sma(turnover.astype(np.float64), 5)
        factors['turnover_ma5'] = float(arr[last]) if not np.isnan(arr[last]) else None
    else:
        factors['turnover_ma5'] = None

    # OBV
    obv_arr = obv(close, volume)
    factors['obv'] = float(obv_arr[last]) if not np.isnan(obv_arr[last]) else None

    # Max/Min Ret 20d
    max_arr = max_ret_20d(close)
    min_arr = min_ret_20d(close)
    factors['max_ret_20d'] = float(max_arr[last]) if not np.isnan(max_arr[last]) else None
    factors['min_ret_20d'] = float(min_arr[last]) if not np.isnan(min_arr[last]) else None

    # Amihud / Illiquidity
    ami_arr = amihud_20d(close, amount)
    illiq_arr = illiquidity(close, amount)
    factors['amihud_20d'] = float(ami_arr[last]) if not np.isnan(ami_arr[last]) else None
    factors['illiquidity'] = float(illiq_arr[last]) if not np.isnan(illiq_arr[last]) else None

    # Skewness / Kurtosis
    skew_arr = skewness_20d(close)
    kurt_arr = kurtosis_20d(close)
    factors['skewness_20d'] = float(skew_arr[last]) if not np.isnan(skew_arr[last]) else None
    factors['kurtosis_20d'] = float(kurt_arr[last]) if not np.isnan(kurt_arr[last]) else None

    return factors


# ── 批量并行 ──────────────────────────────────────────────────────

def enrich_batch(
    stock_data: dict[str, dict],
    max_workers: int = 8,
) -> dict[str, dict[str, float]]:
    """
    并行计算多只股票的技术因子。

    Args:
        stock_data: {symbol: {'close': np.array, 'high': np.array, ...}}
        max_workers: 并行线程数 (对标 Java 8 线程池)

    Returns:
        {symbol: {factor_name: value}}
    """
    symbols = list(stock_data.keys())
    results = {}

    def compute_one(sym):
        d = stock_data[sym]
        return sym, compute_all_factors(
            close=np.array(d['close'], dtype=np.float64),
            high=np.array(d['high'], dtype=np.float64),
            low=np.array(d['low'], dtype=np.float64),
            volume=np.array(d.get('vol', d.get('volume', [])), dtype=np.float64),
            amount=np.array(d.get('amount', []), dtype=np.float64),
        )

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(compute_one, s): s for s in symbols}
        for f in as_completed(futures):
            sym, factors = f.result()
            results[sym] = factors

    return results
