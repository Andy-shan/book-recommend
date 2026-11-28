"""热门榜：评分人数 + 平均分加权的贝叶斯平均，结果缓存 ``book:hot`` 30 分钟。

榜单只把 ``book_id / score / reason`` 放进缓存（轻量、不会把模型实例冻住），
读取时再按 id 回表补水，保证标题、封面等字段始终最新。
"""

from __future__ import annotations

from django.conf import settings
from django.core.cache import cache

from apps.books.models import Book
from apps.recommend.constants import HOT_MIN_VOTES, HOT_TOP_N
from apps.recommend.services.schemas import RecommendationItem
from config.cache_keys import book_hot_key


def compute_hot_books(limit: int = HOT_TOP_N) -> list[RecommendationItem]:
    """全量扫描图书并按热门分排序，生成榜单。

    评分人数为 0 的新书会回落到全站均值附近，不会靠 1 个 5 星冲榜。
    200 本书量级下全量排序开销可忽略；图书量级上去后应改为定时任务离线计算。
    """
    books = list(Book.objects.select_related("category").prefetch_related("tags"))
    if not books:
        return []

    global_avg, _ = Book.global_rating_stats()
    scored = [(book.hot_score(global_avg=global_avg), book) for book in books]
    # 同分时评分人数多的优先，再按 id 保证顺序稳定
    scored.sort(key=lambda pair: (-pair[0], -pair[1].rating_count, pair[1].pk))

    items: list[RecommendationItem] = []
    for rank, (score, book) in enumerate(scored[:limit], start=1):
        if book.rating_count > 0:
            reason = f"热门榜第 {rank} 名｜平均 {book.avg_rating:.1f} 分（{book.rating_count} 人评分）"
        else:
            reason = f"热门榜第 {rank} 名｜新书上架，暂无评分"
        items.append(
            RecommendationItem(
                book=book,
                score=float(score),
                reason=reason,
                source="hot",
            )
        )
    return items


def get_hot_books(limit: int = HOT_TOP_N, use_cache: bool = True) -> list[RecommendationItem]:
    """读热门榜：缓存命中直接用，未命中则计算并回填。

    :param limit: 返回条数（缓存里固定保存 ``HOT_TOP_N`` 条，按需切片）
    :param use_cache: 测试或后台强制刷新时传 ``False``
    """
    key = book_hot_key()
    payload = cache.get(key) if use_cache else None

    if payload is None:
        items = compute_hot_books(limit=HOT_TOP_N)
        cache.set(
            key,
            [item.to_cache_dict() for item in items],
            timeout=getattr(settings, "BOOK_HOT_CACHE_TTL", 1800),
        )
        return items[:limit]

    # 命中缓存：只存了 book_id，这里回表补水（保持缓存中的排名顺序）
    book_ids = [row["book_id"] for row in payload][:limit]
    books = {
        book.pk: book
        for book in Book.objects.select_related("category")
        .prefetch_related("tags")
        .filter(pk__in=book_ids)
    }
    items: list[RecommendationItem] = []
    for row in payload[:limit]:
        book = books.get(row["book_id"])
        if book is None:                                    # 缓存里的书已被删除
            continue
        items.append(
            RecommendationItem(
                book=book,
                score=float(row["score"]),
                reason=str(row["reason"]),
                source=str(row.get("source", "hot")),
            )
        )
    return items


def refresh_hot_cache() -> int:
    """强制重算并刷新热门榜缓存，返回榜单长度（供 Celery 定时任务调用）。"""
    cache.delete(book_hot_key())
    items = compute_hot_books(limit=HOT_TOP_N)
    cache.set(
        book_hot_key(),
        [item.to_cache_dict() for item in items],
        timeout=getattr(settings, "BOOK_HOT_CACHE_TTL", 1800),
    )
    return len(items)


__all__ = ["HOT_MIN_VOTES", "compute_hot_books", "get_hot_books", "refresh_hot_cache"]
