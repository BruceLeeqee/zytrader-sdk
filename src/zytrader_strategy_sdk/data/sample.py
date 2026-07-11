"""示例数据生成器 — 随机游走 OHLCV 用于本地测试。"""
from datetime import date, datetime, timedelta

import numpy as np

from ..types import Symbol, Bar, MarketSnapshot, Volume


def generate_mock_data(
    symbols: list[str],
    days: int = 252,
    start_date: date | None = None,
    seed: int = 42,
) -> list[MarketSnapshot]:
    """生成随机游走 OHLCV 数据，用于本地快速验证策略逻辑。"""
    rng = np.random.default_rng(seed)
    if start_date is None:
        start_date = date.today() - timedelta(days=days + 10)

    snapshots = []
    prices = {s: rng.uniform(5, 200) for s in symbols}

    for i in range(days):
        current_date = start_date + timedelta(days=i)
        if current_date.weekday() >= 5:
            continue

        bars = {}
        for sym in symbols:
            daily_return = rng.normal(0.0003, 0.02)
            close_px = round(prices[sym] * (1 + daily_return), 2)
            close_px = max(close_px, 0.5)
            high_px = round(close_px * (1 + abs(rng.normal(0, 0.01))), 2)
            low_px = round(close_px * (1 - abs(rng.normal(0, 0.01))), 2)
            if low_px > close_px:
                low_px = close_px
            open_px = round(prices[sym], 2)
            vol = int(rng.integers(100000, 10000000) // 100 * 100)

            bars[Symbol(sym)] = Bar(
                symbol=Symbol(sym),
                timestamp=datetime(current_date.year, current_date.month, current_date.day),
                period="1d",
                open=open_px, high=high_px, low=low_px, close=close_px,
                volume=Volume(vol), amount=close_px * vol,
                pre_close=prices[sym],
                change_pct=(close_px / prices[sym] - 1) if prices[sym] > 0 else 0,
            )
            prices[sym] = close_px

        snapshots.append(MarketSnapshot(
            timestamp=datetime(current_date.year, current_date.month, current_date.day),
            bars=bars,
        ))
    return snapshots
