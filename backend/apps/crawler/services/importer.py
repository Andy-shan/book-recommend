"""原始条目 → ``books.Book`` 的入库流程。

规则：

1. 清洗后没有书名 → ``invalid``，不写库；
2. **有 ISBN 先按 ISBN 查重**，没有 ISBN 再按「书名(忽略大小写) + 作者(忽略大小写)」查重；
   命中则标记 ``duplicate`` 并挂上已有图书，不覆盖用户数据；
3. 新建图书时按清洗出的分类 / 标签做 ``get_or_create``，不新建重复分类；
4. 外部评分只留在 raw 表（``external_rating``），**不写进 Book 的评分汇总字段**，
   否则会和「评分只来自真实用户」的口径冲突，也会污染 ItemCF 的评分矩阵。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.books.models import Book, Category, Tag

from ..models import CrawlJob, CrawlRawBook
from .base import RawBookItem
from .cleaner import CleanedBook, clean_item

logger = logging.getLogger("apps.crawler")


@dataclass
class ImportStats:
    """一次入库的统计结果。"""

    imported: int = 0
    duplicate: int = 0
    invalid: int = 0
    failed: int = 0

    def as_dict(self) -> dict[str, int]:
        return {
            "imported": self.imported,
            "duplicate": self.duplicate,
            "invalid": self.invalid,
            "failed": self.failed,
        }


def _to_item(raw: CrawlRawBook) -> RawBookItem:
    """raw 行 → 清洗层的统一结构。"""
    payload = raw.payload if isinstance(raw.payload, dict) else {}
    return RawBookItem(
        title=raw.title,
        author=raw.author,
        isbn=raw.isbn,
        cover_url=raw.cover_url,
        description=raw.description,
        subjects=list(raw.subjects or []),
        rating=raw.external_rating,
        rating_count=raw.external_rating_count,
        external_id=raw.external_id,
        payload=payload,
    )


def find_existing(title: str, author: str, isbn: str | None) -> Book | None:
    """先 ISBN 精确，再书名+作者精确。

    注意：作者是「佚名」时**不做**书名+作者匹配 —— 那只是占位符，不代表同一本书，
    否则同名不同作者的图书会被误判成重复。
    """
    if isbn:
        book = Book.objects.filter(isbn=isbn).first()
        if book:
            return book
    if not author or author == "佚名":
        return None
    return Book.objects.filter(title__iexact=title, author__iexact=author).first()


def create_book(cleaned: CleanedBook, *, with_isbn: bool = True) -> Book:
    """把清洗结果写成 Book（含分类/标签）。"""
    category = None
    if cleaned.category:
        category, _ = Category.objects.get_or_create(name=cleaned.category)

    book = Book.objects.create(
        title=cleaned.title,
        author=cleaned.author,
        isbn=cleaned.isbn if with_isbn else None,
        cover_url=cleaned.cover_url,
        description=cleaned.description,
        category=category,
    )
    if cleaned.tags:
        book.tags.set([Tag.objects.get_or_create(name=name)[0] for name in cleaned.tags])
    return book


def import_raws(job: CrawlJob, *, dry_run: bool = False, limit: int | None = None) -> ImportStats:
    """清洗并入库某任务下的全部待处理条目。

    :param job: 目标任务
    :param dry_run: 只统计、不写库（用于上线前试跑）
    :param limit: 本次最多处理多少条
    """
    stats = ImportStats()
    queryset = job.raws.filter(status=CrawlRawBook.STATUS_PENDING).order_by("id")
    if limit:
        queryset = queryset[:limit]

    for raw in queryset:
        cleaned = clean_item(_to_item(raw))
        raw.fingerprint = cleaned.fingerprint
        raw.notes = cleaned.notes

        if not cleaned.is_valid:
            stats.invalid += 1
            if not dry_run:
                raw.status = CrawlRawBook.STATUS_INVALID
                raw.save(update_fields=["fingerprint", "notes", "status"])
            continue

        existing = find_existing(cleaned.title, cleaned.author, cleaned.isbn)
        if existing is not None:
            stats.duplicate += 1
            if not dry_run:
                raw.book = existing
                raw.status = CrawlRawBook.STATUS_DUPLICATE
                raw.imported_at = timezone.now()
                raw.save(update_fields=["fingerprint", "notes", "book", "status", "imported_at"])
            continue

        if dry_run:
            stats.imported += 1
            continue

        try:
            with transaction.atomic():
                book = create_book(cleaned)
                raw.book = book
                raw.status = CrawlRawBook.STATUS_IMPORTED
                raw.imported_at = timezone.now()
                raw.save(update_fields=["fingerprint", "notes", "book", "status", "imported_at"])
            stats.imported += 1
        except IntegrityError:
            # ISBN 唯一索引撞车（同批重复 / 并发）：清掉 ISBN 再试一次，书目本身保留
            try:
                with transaction.atomic():
                    book = create_book(cleaned, with_isbn=False)
                    raw.book = book
                    raw.status = CrawlRawBook.STATUS_IMPORTED
                    raw.notes = [*cleaned.notes, "isbn_conflict"]
                    raw.imported_at = timezone.now()
                    raw.save(update_fields=["fingerprint", "notes", "book", "status", "imported_at"])
                stats.imported += 1
            except Exception:  # noqa: BLE001 - 单条失败不中断整批
                logger.exception("入库失败：raw=%s", raw.pk)
                stats.failed += 1

    if not dry_run:
        job.imported_count += stats.imported
        job.duplicate_count += stats.duplicate
        job.invalid_count += stats.invalid
        job.save(update_fields=["imported_count", "duplicate_count", "invalid_count"])
    return stats


def finish_job(job: CrawlJob, *, status: str, message: str = "") -> None:
    """收尾：写任务状态与完成时间。"""
    job.status = status
    job.message = message
    job.finished_at = timezone.now()
    job.save(update_fields=["status", "message", "finished_at"])
