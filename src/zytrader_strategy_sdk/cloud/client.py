"""云端客户端 — 调用 zytrader 后端 API（需 License Key）。"""
from __future__ import annotations

from typing import Any
import json


class CloudClient:
    """Zytrader 云端 API 客户端。

    用法:
        client = CloudClient(api_key="zt_pro_xxxxx")
        result = client.run_backtest("strategy.py", start="2020-01-01", end="2025-12-31")
    """

    def __init__(self, api_key: str = "", base_url: str | None = None):
        import os
        # base_url 优先级: 显式参数 > 环境变量 ZYTRADER_API_URL > 本地 trading 默认
        if base_url is None:
            base_url = os.environ.get("ZYTRADER_API_URL", "http://localhost:8901")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    @property
    def headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def run_backtest(
        self,
        strategy_file: str,
        symbols: list[str] | None = None,
        start: str = "2024-01-01",
        end: str = "2025-12-31",
        initial_cash: float = 1_000_000,
        period: str = "1d",
    ) -> dict[str, Any]:
        """云端回测 — 全量数据 + 分布式引擎。"""
        import httpx
        import os

        # 读取策略文件内容
        if os.path.exists(strategy_file):
            with open(strategy_file, "r", encoding="utf-8") as f:
                source_code = f.read()
        else:
            source_code = strategy_file  # 直接传代码字符串

        async with httpx.AsyncClient(timeout=300) as client:
            resp = await client.post(
                f"{self.base_url}/v2/trading/backtest/run",
                headers=self.headers,
                json={
                    "source_code": source_code,
                    "symbols": symbols or [],
                    "start_date": start,
                    "end_date": end,
                    "initial_cash": initial_cash,
                    "period": period,
                },
            )
            return resp.json()

    async def get_result(self, task_id: str) -> dict[str, Any]:
        """获取云端回测结果。"""
        import httpx

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"{self.base_url}/v2/trading/backtest/result/{task_id}",
                headers=self.headers,
            )
            return resp.json()

    async def get_status(self, task_id: str) -> dict[str, Any]:
        """查询回测任务状态。"""
        import httpx

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{self.base_url}/v2/trading/backtest/status/{task_id}",
                headers=self.headers,
            )
            return resp.json()
