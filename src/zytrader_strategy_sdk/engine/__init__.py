"""本地回测引擎 — 无需连接服务器即可运行策略。"""
from .context import MinimalContext
from .loop import run_backtest

__all__ = ["MinimalContext", "run_backtest"]
