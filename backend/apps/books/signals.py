"""图书域信号：图书本身变化时失效相关缓存。

- 图书增/改/删 → 删除 ``book:detail:{id}`` 与 ``book:hot``
- 图书标签变更（M2M）→ 删除 ``book:detail:{id}``
"""

from __future__ import annotations

from typing import Any

from django.core.cache import cache
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from apps.books.models import Book
from config.cache_keys import book_detail_key, book_hot_key


def _invalidate_for_book(book_id: int | None) -> None:
    """删除单本详情 + 热门榜（榜单依赖评分/图书集合）。"""
    if book_id is None:
        cache.delete(book_hot_key())
        return
    cache.delete_many([book_detail_key(book_id), book_hot_key()])


@receiver(post_save, sender=Book, dispatch_uid="books.book_saved_invalidate_cache")
def book_saved(sender: type[Book], instance: Book, **kwargs: Any) -> None:
    """图书保存后失效缓存。"""
    _invalidate_for_book(instance.pk)


@receiver(post_delete, sender=Book, dispatch_uid="books.book_deleted_invalidate_cache")
def book_deleted(sender: type[Book], instance: Book, **kwargs: Any) -> None:
    """图书删除后失效缓存（此时 instance.pk 仍在）。"""
    _invalidate_for_book(instance.pk)


@receiver(m2m_changed, sender=Book.tags.through, dispatch_uid="books.book_tags_invalidate_cache")
def book_tags_changed(
    sender: Any,
    instance: Book,
    action: str,
    reverse: bool,
    **kwargs: Any,
) -> None:
    """标签关系变更后失效详情缓存（详情里带标签）。"""
    if action in {"post_add", "post_remove", "post_clear"}:
        cache.delete(book_detail_key(instance.pk))
