"""推荐结果数据结构（与 Django 解耦，单元测试可直接 import）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # 仅类型检查时导入，避免运行时循环依赖
    from apps.books.models import Book


@dataclass(slots=True)
class RecommendationItem:
    """一条推荐结果。

    - ``book``：图书实例（缓存读回时由 ``book_id`` 回表补水）
    - ``score``：推荐得分（ItemCF 预测分或热门分）
    - ``reason``：可解释文案，前端"为什么推荐"标签直接展示
    - ``source``：``itemcf`` / ``hot``
    """

    book: "Book"
    score: float
    reason: str
    source: str = "itemcf"

    def to_cache_dict(self) -> dict[str, Any]:
        """序列化成可缓存结构：只落 ``book_id``，避免把模型实例冻进 Redis。"""
        return {
            "book_id": self.book.pk,
            "score": round(float(self.score), 4),
            "reason": self.reason,
            "source": self.source,
        }


@dataclass(slots=True)
class RecommendResult:
    """推荐接口的完整返回（含策略与是否命中缓存）。"""

    items: list[RecommendationItem]
    strategy: str
    cached: bool
