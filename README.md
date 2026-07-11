# ZyTrader Strategy SDK

[![PyPI version](https://img.shields.io/pypi/v/zytrader-strategy-sdk)](https://pypi.org/project/zytrader-strategy-sdk/)
[![Python](https://img.shields.io/pypi/pyversions/zytrader-strategy-sdk)](https://pypi.org/project/zytrader-strategy-sdk/)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**一次编写，本地回测，云端加速。**

`zytrader-strategy-sdk` 是 ZyTrader 量化交易平台的策略开发工具包。提供策略协议、100+ 技术指标、本地回测引擎和云端 API 客户端。策略代码在本地开发和验证，无需任何服务器即可运行回测；需要全量数据和分布式加速时，一键切换云端引擎。

## 快速上手

```bash
pip install zytrader-strategy-sdk
```

```python
# my_strategy.py — 完整的双均线策略
import numpy as np
from zytrader_strategy_sdk import strategy, sma, cross_above, cross_below, calc_position_size

@strategy(name="双均线金叉", period="1d")
class MACrossStrategy:
    def __init__(self):
        self.history = {}

    async def on_bar(self, ctx, snapshot):
        for sym, bar in snapshot.bars.items():
            self.history.setdefault(sym.code, []).append(bar.close)
            closes = np.array(self.history[sym.code][-50:])
            if len(closes) < 20: continue

            ma5, ma20 = sma(closes, 5), sma(closes, 20)
            if cross_above(ma5, ma20)[-1] and not ctx.has_position(sym):
                qty = ctx.calc_position_size(bar.close, 0.1)
                await ctx.buy(sym, bar.close, qty, reason="金叉买入")
            elif cross_below(ma5, ma20)[-1] and ctx.has_position(sym):
                await ctx.sell_all(sym, bar.close, reason="死叉卖出")
```

```bash
$ zybt my_strategy.py

==================================================
 策略:         双均线金叉
 初始资金:     1,000,000
 最终净值:     1,036,441
 总收益率:     +3.64%
 年化收益:     +11.06%
 夏普比率:     1.55
 最大回撤:     1.39%
 交易次数:     69
 耗时:         0.08s
==================================================
```

## 功能特性

### 策略开发框架
- **协议驱动**：通过 Python `Protocol` 定义策略接口，无需继承基类
- **`@strategy` 装饰器**：声明策略元数据（名称、周期、版本），自动注册到引擎
- **完整生命周期**：`on_start` → `on_selection` → `on_bar` → `on_stop` 四阶段回调
- **本地即云端**：本地编写的策略代码无需修改即可部署到 ZyTrader Cloud

### 技术指标库（全部从 OHLCV 实时计算）

| 类别 | 函数 | 说明 |
|------|------|------|
| 趋势类 | `sma`, `ema`, `wma` | 简单/指数/加权移动平均 |
| 动量类 | `rsi`, `macd`, `stochastic` | 相对强弱/MACD/随机指标 |
| 波动类 | `bollinger`, `atr` | 布林带/真实波幅 |
| 交叉检测 | `cross_above`, `cross_below` | 金叉/死叉信号 |

### 本地回测引擎
- **零服务器依赖**：不需要 Docker、不需要数据库，纯本地运行
- **MinimalContext**：完整实现策略上下文（下单、持仓查询、资金管理、回撤计算）
- **模拟数据**：内置随机游走 OHLCV 生成器，固定种子可复现
- **真实数据**：支持本地 Parquet 文件读取（Hive 分区格式）

### 云端客户端
- **CloudClient**：调用 ZyTrader Cloud API 获取全量数据和分布式加速
- **License Key 分级**：Free（本地）/ Pro（全A股日线）/ Elite（分钟级）

### 示例数据
随包附带 2026 年 1-5 月真实 A 股日线数据（95 个交易日，仅 OHLCV，不含因子），压缩后约 20MB。

## CLI 命令

```bash
zybt strategy.py                     # 使用内置示例数据回测
zybt strategy.py --data ./my_data    # 使用自有数据目录
zybt strategy.py --cash 500000       # 自定义初始资金
zybt strategy.py --days 120          # 自定义回测天数
zybt strategy.py --stocks 50         # 自定义股票数量
zybt strategy.py --seed 123          # 自定义随机种子
zybt strategy.py --json --quiet      # JSON 输出（脚本集成用）
```

## API 文档

```python
# 策略装饰器与协议
from zytrader_strategy_sdk import strategy, StrategyContext

# 技术指标
from zytrader_strategy_sdk import (
    sma, ema, wma,                # 趋势类
    rsi, macd, stochastic,        # 动量类
    bollinger, atr,               # 波动类
    cross_above, cross_below,     # 交叉检测
)

# 排名与仓位
from zytrader_strategy_sdk import (
    rank_by,                       # 多因子排名
    calc_position_size,            # 仓位计算（组合比例法）
    calc_equal_weight_shares,      # 等权分配
    calc_kelly_fraction,           # 凯利公式
    calc_risk_based_size,          # 风险敞口法
)

# 本地引擎
from zytrader_strategy_sdk.engine import run_backtest, MinimalContext

# 云端客户端
from zytrader_strategy_sdk.cloud import CloudClient
client = CloudClient(api_key="zt_pro_xxxxx")
result = await client.run_backtest("strategy.py", start="2020-01-01", end="2025-12-31")
```

## 架构

```
zytrader_strategy_sdk/
├── protocol.py           # StrategyProtocol 策略接口协议
├── types.py              # 领域类型（Symbol, Bar, Trade, Position 等）
├── decorators.py         # @strategy 装饰器
├── indicators/           # 技术指标库
│   ├── trend.py          # SMA / EMA / WMA
│   ├── momentum.py       # RSI / MACD / Stochastic
│   ├── volatility.py     # Bollinger / ATR
│   └── cross.py          # 交叉信号检测
├── ranking.py            # 多因子排名（Z-score / 百分位）
├── sizing.py             # 仓位计算（比例法/等权/凯利/风险敞口）
├── engine/               # 本地回测引擎
│   ├── context.py        # MinimalContext（单机版策略上下文）
│   └── loop.py           # 回测循环 + 策略加载器
├── data/                 # 数据层
│   ├── sample.py         # 模拟数据生成器
│   └── local_store.py    # 本地 Parquet/CSV 读取器
├── cloud/                # 云端客户端
│   └── client.py         # CloudClient（REST API 调用）
├── runner.py             # CLI 入口（zybt 命令）
├── examples/             # 策略示例
│   ├── 01_ma_crossover.py       # 双均线金叉策略
│   ├── 02_momentum_rotation.py  # 周度动量轮动策略
│   └── 03_mean_reversion.py     # 布林带均值回归策略
├── sample_data/          # 示例数据（95天真实A股OHLCV）
└── tests/                # 单元测试
```

## 定价层级

| 层级 | 价格 | 数据范围 | 最大标的 | 回测速度 | 实盘交易 |
|------|------|----------|----------|----------|----------|
| **Free** | 免费 | 内置示例数据 | 100 | 单核本地 | ❌ |
| **Pro** | ¥299/月 | 全A股 10年+ 日线 | 5,000+ | 4核云端 | ❌ |
| **Elite** | ¥999/月 | 全A股 10年+ 分钟级 | 5,000+ | 16核云端 | ✅ 模拟盘 |
| **Enterprise** | 定制 | 全市场 Tick级 | 全量 | GPU集群 | ✅ 实盘 |

## 依赖

- Python >= 3.11
- numpy >= 2.0
- pyarrow >= 15.0（Parquet 文件读取）
- httpx >= 0.27（可选，云端 API 调用）

## 从源码安装

```bash
git clone https://github.com/zytrader/zytrader-sdk
cd zytrader-sdk
pip install -e .
```

## 相关项目

| 项目 | 说明 |
|------|------|
| [zytrader-desktop](https://github.com/zytrader/zytrader-desktop) | 桌面端 AI 量化工作站（Electron + Angular） |
| zytrader-deep-agent | 后端服务（私有仓库：回测引擎 + 微服务 + AI Agent + SaaS Web） |

## 许可证

MIT License — 自由使用、修改和分发。
