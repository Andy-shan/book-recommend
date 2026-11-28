"""采集来源注册表。

新增数据源只需在这里登记，命令与入库流程无需改动。
"""

from __future__ import annotations

from .base import BaseSource, CrawlerError, RawBookItem
from .crossref import CrossrefSource
from .csv_source import CsvSource
from .openalex import OpenAlexSource

SOURCE_REGISTRY: dict[str, type[BaseSource]] = {
    CrossrefSource.name: CrossrefSource,
    OpenAlexSource.name: OpenAlexSource,
    CsvSource.name: CsvSource,
}


def get_source(name: str) -> BaseSource:
    """按名称实例化数据源；未知来源直接报错。"""
    source_class = SOURCE_REGISTRY.get(name)
    if source_class is None:
        raise CrawlerError(f"未知数据源：{name}（可选：{', '.join(SOURCE_REGISTRY)}）")
    return source_class()


__all__ = [
    "BaseSource",
    "CrawlerError",
    "RawBookItem",
    "SOURCE_REGISTRY",
    "get_source",
]
