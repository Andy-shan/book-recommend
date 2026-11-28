"""推荐结果缓存层：``rec:user:{user_id}``，TTL 24h。

缓存结构（JSON 友好、只存 book_id，读取时回表补水）::

    {
        "generated_at": "2026-11-28T15:04:05+08:00",
        "strategy": "itemcf" | "hot",
        "items": [{"book_id": 12, "score": 4.31, "reason": "...", "source": "itemcf"}]
    }
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.books.models import Book
from apps.recommend.services.schemas import RecommendationItem, RecommendResult
from config.cache_keys import rec_user_key


def load_cached_recommendations(user_id: int) -> RecommendResult | None:
    """读取用户推荐缓存。

    :return: 命中且能回表补水时返回 :class:`RecommendResult`（``cached=True``）；
        未命中、或缓存里的图书已全部被删除时返回 ``None``（交由上层重算）。
    """
    payload = cache.get(rec_user_key(user_id))
    if not isinstance(payload, dict):
        return None

    rows: list[dict[str, Any]] = payload.get("items") or []
    if not rows:
        # 合法命中：该用户当前确实没有推荐（例如全站无书）
        return RecommendResult(items=[], strategy=str(payload.get("strategy", "hot")), cached=True)

    book_ids = [int(row["book_id"]) for row in rows]
    books = {
        book.pk: book
        for book in Book.objects.select_related("category")
        .prefetch_related("tags")
        .filter(pk__in=book_ids)
    }

    items: list[RecommendationItem] = []
    for row in rows:
        book = books.get(int(row["book_id"]))
        if book is None:                                   # 图书被删除，跳过
            continue
        items.append(
            RecommendationItem(
                book=book,
                score=float(row.get("score", 0)),
                reason=str(row.get("reason", "")),
                source=str(row.get("source", "itemcf")),
            )
        )

    if not items:
        cache.delete(rec_user_key(user_id))                # 数据已失效，清掉脏缓存
        return None

    return RecommendResult(items=items, strategy=str(payload.get("strategy", "itemcf")), cached=True)


def save_cached_recommendations(user_id: int, items: list[RecommendationItem], strategy: str) -> None:
    """把推荐结果写入 Redis（TTL 取 ``settings.REC_CACHE_TTL``，默认 24h）。"""
    cache.set(
        rec_user_key(user_id),
        {
            "generated_at": timezone.now().isoformat(),
            "strategy": strategy,
            "items": [item.to_cache_dict() for item in items],
        },
        timeout=getattr(settings, "REC_CACHE_TTL", 86400),
    )


def invalidate_user_recommendations(user_id: int) -> None:
    """主动失效某个用户的推荐缓存（评分/收藏变化时由信号调用）。"""
    cache.delete(rec_user_key(user_id))
