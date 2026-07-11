"""本地 Parquet 数据读取器。支持 Hive 分区格式。"""
from pathlib import Path
from datetime import date
from typing import Optional


class LocalDataStore:
    """从本地 Parquet 文件目录读取市场数据。

    目录格式（Hive 分区）:
        data_dir/
        ├── trade_date=2024-01-02/
        │   └── data.parquet
        ├── trade_date=2024-01-03/
        │   └── data.parquet
        └── ...
    """

    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self._cache: dict[str, list] = {}

    def list_dates(self) -> list[str]:
        """列出所有可用的交易日。"""
        dates = []
        for d in sorted(self.data_dir.iterdir()):
            if d.is_dir() and d.name.startswith("trade_date="):
                dates.append(d.name.split("=", 1)[1])
        return dates

    def load_day(self, trade_date: str | date, symbols: Optional[list[str]] = None):
        """加载单个交易日的数据，返回 MarketSnapshot 兼容结构。"""
        import pyarrow.parquet as pq

        if isinstance(trade_date, date):
            trade_date = trade_date.isoformat()

        path = self.data_dir / f"trade_date={trade_date}" / "data.parquet"
        if not path.exists():
            raise FileNotFoundError(f"数据文件不存在: {path}")

        table = pq.read_table(path)
        df = table.to_pandas()

        if symbols:
            df = df[df["symbol"].isin(symbols)]

        from ..types import Symbol, Bar, MarketSnapshot, Volume
        from datetime import datetime

        bars = {}
        for _, row in df.iterrows():
            sym = Symbol(str(row["symbol"]))
            bars[sym] = Bar(
                symbol=sym,
                timestamp=datetime.strptime(trade_date, "%Y-%m-%d"),
                period="1d",
                open=float(row.get("open", row.get("close", 0))),
                high=float(row.get("high", row.get("close", 0))),
                low=float(row.get("low", row.get("close", 0))),
                close=float(row["close"]),
                volume=Volume(int(row.get("vol", row.get("volume", 0)))),
                amount=float(row.get("amount", 0)),
                pre_close=float(row.get("pre_close", row.get("open", 0))),
                change_pct=float(row.get("change_pct", 0)),
            )

        return MarketSnapshot(
            timestamp=datetime.strptime(trade_date, "%Y-%m-%d"),
            bars=bars,
        )

    def load_date_range(self, start: str, end: str, symbols: Optional[list[str]] = None):
        """加载日期范围内的所有数据。"""
        import pyarrow.dataset as ds

        dataset = ds.dataset(
            self.data_dir,
            partitioning="hive",
            format="parquet",
        )
        # 过滤日期范围
        filter_expr = (ds.field("trade_date") >= start) & (ds.field("trade_date") <= end)
        table = dataset.to_table(filter=filter_expr)
        df = table.to_pandas()

        if symbols:
            df = df[df["symbol"].isin(symbols)]

        return df
