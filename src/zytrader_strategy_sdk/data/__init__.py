"""数据层 — 本地 Parquet 读取和示例数据生成。"""
from .sample import generate_mock_data
from .local_store import LocalDataStore

__all__ = ["generate_mock_data", "LocalDataStore"]
