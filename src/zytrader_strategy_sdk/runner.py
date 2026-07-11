"""
独立策略运行器 — 无需 zytrader-trading 引擎即可运行策略文件。

用法:
    # 模拟数据（默认 252 天、100万资金）
    python -m zytrader_strategy_sdk.runner strategy.py

    # 自定义参数
    python -m zytrader_strategy_sdk.runner strategy.py --cash 500000 --days 120 --stocks 10

    # 也可以直接传入文件路径
    python -m zytrader_strategy_sdk.runner downloaded-strategies/strategy_01_xxx.py

生成的模拟数据为随机游走 OHLCV，适用于快速验证策略逻辑是否正确。
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np

from .engine.context import MinimalContext
from .engine.loop import load_strategy_from_file, run_backtest
from .data.sample import generate_mock_data


# 
# CLI
# 

def main():
    parser = argparse.ArgumentParser(
        description="ZyTrader 策略独立运行器 — 使用模拟数据快速验证策略逻辑",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m zytrader_strategy_sdk.runner strategy.py
  python -m zytrader_strategy_sdk.runner strategy.py --cash 500000 --days 120 --stocks 5
  python -m zytrader_strategy_sdk.runner strategy.py --json --quiet
        """,
    )
    parser.add_argument("file", help="策略 .py 文件路径")
    parser.add_argument("--cash", type=float, default=1_000_000, help="初始资金 (默认: 1,000,000)")
    parser.add_argument("--days", type=int, default=252, help="回测天数 (默认: 252)")
    parser.add_argument("--stocks", type=int, default=20, help="模拟股票数量 (默认: 20)")
    parser.add_argument("--seed", type=int, default=42, help="随机种子 (默认: 42)")
    parser.add_argument("--json", action="store_true", help="JSON 格式输出结果")
    parser.add_argument("--quiet", action="store_true", help="静默模式（仅输出结果）")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"错误: 文件不存在: {args.file}")
        sys.exit(1)

    # 生成模拟股票代码
    symbols = [f"{600000 + i:06d}" for i in range(args.stocks)]

    if not args.quiet:
        print(f" 策略文件: {args.file}")
        print(f" 初始资金: {args.cash:,.0f}")
        print(f" 回测天数: {args.days}")
        print(f" 模拟股票: {len(symbols)} 只")
        print()

    # 加载策略
    if not args.quiet:
        print(" 加载策略...")
    try:
        strategy_cls = load_strategy_from_file(args.file)
    except Exception as e:
        print(f" 加载失败: {e}")
        sys.exit(1)

    if not args.quiet:
        name = getattr(strategy_cls, '_strategy_name', strategy_cls.__name__)
        print(f"   策略: {name}")

    # 生成数据
    if not args.quiet:
        print(" 生成模拟数据...")
    snapshots = generate_mock_data(symbols, days=args.days, seed=args.seed)
    if not args.quiet:
        print(f"   共 {len(snapshots)} 个交易日")
        print()
        print(" 运行回测...")

    # 运行（静默模式重定向 stdout 避免策略日志干扰 JSON）
    if args.quiet or args.json:
        import io
        old_stdout = sys.stdout
        sys.stdout = io.StringIO()
        try:
            result = asyncio.run(run_backtest(strategy_cls, symbols, snapshots, args.cash, verbose=False))
        finally:
            sys.stdout = old_stdout
    else:
        result = asyncio.run(run_backtest(strategy_cls, symbols, snapshots, args.cash, verbose=True))

    if args.json:
        print(json.dumps({k: v for k, v in result.items() if k not in ('nav_history', 'trades')}, indent=2, ensure_ascii=False))
    else:
        print()
        print("=" * 50)
        print(" 回测结果")
        print("=" * 50)
        print(f"  策略:         {result['strategy_name']}")
        print(f"  初始资金:     {result['initial_cash']:,.0f}")
        print(f"  最终净值:     {result['final_nav']:,.0f}")
        print(f"  总收益率:     {result['total_return_pct']:+.2f}%")
        print(f"  年化收益:     {result['annualized_return']*100:+.2f}%")
        print(f"  年化波动率:   {result['annual_volatility']*100:.2f}%")
        print(f"  夏普比率:     {result['sharpe_ratio']:.2f}")
        print(f"  最大回撤:     {result['max_drawdown']*100:.2f}%")
        print(f"  交易次数:     {result['total_trades']}")
        print(f"  交易天数:     {result['trading_days']}")
        print(f"  耗时:         {result['elapsed_seconds']:.2f}s")

        # 最近5笔交易
        trades = result['trades']
        if trades:
            recent = trades[-5:]
            print(f"\n  最近交易:")
            for t in recent:
                print(f"    {t['date']} {t['side']:4s} {t['symbol']} x{t['quantity']:,} @{t['price']:.2f} = {t['amount']:,.0f}")


if __name__ == "__main__":
    main()
