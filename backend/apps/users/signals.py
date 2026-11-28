"""用户域信号：评分/评论/收藏变化时维护图书汇总与缓存一致性。

- ``Rating`` 增删改 → 重算 ``Book.rating_count/rating_sum/avg_rating``
- 同时失效 ``book:detail:{book_id}``、``book:hot``、``rec:user:{user_id}``
  （评分变了，该用户的个性化推荐必须重算）
- ``Comment`` / ``Favorite`` 变化 → 只失效图书详情（详情里含评论与用户态）
"""

from __future__ import annotations

from typing import Any

from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.books.models import Book
from apps.analytics.services.cache import bump_version
from apps.users.models import Comment, Favorite, Rating
from config.cache_keys import book_detail_key, book_hot_key, rec_user_key


def _refresh_book_and_invalidate(user_id: int, book_id: int) -> None:
    """重算图书评分汇总，并清理与本次变更相关的缓存。"""
    book = Book.objects.filter(pk=book_id).first()
    if book is not None:
        book.refresh_rating_summary()
    cache.delete_many(
        [
            book_detail_key(book_id),
            book_hot_key(),
            rec_user_key(user_id),
        ]
    )
    # 评分变化会影响评分分布 / 相似书对等聚合结果，递增版本号整体失效
    bump_version()


@receiver(post_save, sender=Rating, dispatch_uid="users.rating_saved")
def rating_saved(sender: type[Rating], instance: Rating, **kwargs: Any) -> None:
    """新建或改分。"""
    _refresh_book_and_invalidate(instance.user_id, instance.book_id)


@receiver(post_delete, sender=Rating, dispatch_uid="users.rating_deleted")
def rating_deleted(sender: type[Rating], instance: Rating, **kwargs: Any) -> None:
    """取消评分。"""
    _refresh_book_and_invalidate(instance.user_id, instance.book_id)


@receiver(post_save, sender=Comment, dispatch_uid="users.comment_saved")
@receiver(post_delete, sender=Comment, dispatch_uid="users.comment_deleted")
def comment_changed(sender: type[Comment], instance: Comment, **kwargs: Any) -> None:
    """评论变化 → 详情缓存失效（详情页带最近评论）。"""
    cache.delete(book_detail_key(instance.book_id))


@receiver(post_save, sender=Favorite, dispatch_uid="users.favorite_saved")
@receiver(post_delete, sender=Favorite, dispatch_uid="users.favorite_deleted")
def favorite_changed(sender: type[Favorite], instance: Favorite, **kwargs: Any) -> None:
    """收藏变化 → 详情缓存失效（详情里含 is_favorite 之外的收藏计数相关展示）。"""
    cache.delete(book_detail_key(instance.book_id))
