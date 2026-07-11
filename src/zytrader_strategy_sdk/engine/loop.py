"""回测循环 — 单机版核心逻辑。"""
import importlib.util
import time
from typing import Any

import numpy as np

from ..types import OrderSide
from .context import MinimalContext


def load_strategy_from_file(filepath: str):
    """从 .py 文件动态加载策略类。"""
    spec = importlib.util.spec_from_file_location("user_strategy", filepath)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载文件: {filepath}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for name in dir(module):
        obj = getattr(module, name)
        if isinstance(obj, type) and hasattr(obj, '_zytrader_strategy'):
            return obj
        if isinstance(obj, type) and hasattr(obj, 'on_bar') and name not in ('StrategyProtocol', 'StrategyContext'):
            return obj

    raise RuntimeError(f"文件中未找到策略类（需要 @strategy 装饰器或 on_bar 方法）: {filepath}")


async def run_backtest(
    strategy_cls: type,
    symbols: list[str],
    snapshots: list,
    initial_cash: float = 1_000_000,
    verbose: bool = True,
) -> dict[str, Any]:
    """运行回测并返回结果字典。"""
    ctx = MinimalContext(initial_cash=initial_cash)

    try:
        strategy = strategy_cls()
    except TypeError:
        strategy = strategy_cls.__new__(strategy_cls)

    start_time = time.time()

    if hasattr(strategy, 'on_start'):
        await strategy.on_start(ctx)

    nav_history = []
    for i, snap in enumerate(snapshots):
        ctx._current_date = snap.timestamp.date() if hasattr(snap.timestamp, 'date') else snap.timestamp

        if hasattr(strategy, 'on_selection'):
            await strategy.on_selection(ctx)

        await strategy.on_bar(ctx, snap)

        ctx.mark_to_market(snap)

        nav_history.append({
            "date": str(ctx._current_date),
            "nav": round(ctx.nav, 2),
            "cash": round(ctx.cash, 2),
            "market_value": round(ctx.market_value, 2),
            "drawdown": round(ctx.max_drawdown, 4),
        })

        if verbose and (i + 1) % 50 == 0:
            print(f"  Day {i+1}/{len(snapshots)} | NAV: {ctx.nav:,.0f} | Return: {ctx.cumulative_return*100:+.2f}%")

    if hasattr(strategy, 'on_stop'):
        await strategy.on_stop(ctx)

    elapsed = time.time() - start_time

    total_return = ctx.cumulative_return
    n_days = max(len(nav_history), 1)
    annualized_return = (1 + total_return) ** (252 / n_days) - 1 if n_days > 0 else 0

    navs = np.array([h["nav"] for h in nav_history])
    daily_returns = np.diff(navs) / navs[:-1] if len(navs) > 1 else np.array([0])
    annual_volatility = float(np.std(daily_returns) * np.sqrt(252)) if len(daily_returns) > 0 else 0

    excess = daily_returns - 0.03 / 252
    sharpe = float(np.mean(excess) * 252 / annual_volatility) if annual_volatility > 0 else 0

    return {
        "strategy": strategy_cls.__name__,
        "strategy_name": getattr(strategy_cls, '_strategy_name', strategy_cls.__name__),
        "initial_cash": initial_cash,
        "final_nav": round(ctx.nav, 2),
        "total_return": round(total_return, 4),
        "total_return_pct": round(total_return * 100, 2),
        "annualized_return": round(annualized_return, 4),
        "annual_volatility": round(annual_volatility, 4),
        "sharpe_ratio": round(sharpe, 2),
        "max_drawdown": round(ctx.max_drawdown, 4),
        "total_trades": len(ctx._trades),
        "trading_days": len(nav_history),
        "elapsed_seconds": round(elapsed, 2),
        "nav_history": nav_history,
        "trades": [
            {
                "date": str(t.trade_date),
                "symbol": t.symbol.code,
                "side": "BUY" if t.side == OrderSide.BUY else "SELL",
                "quantity": t.quantity,
                "price": round(t.price, 2),
                "amount": round(t.amount, 2),
            }
            for t in ctx._trades
        ],
    }
