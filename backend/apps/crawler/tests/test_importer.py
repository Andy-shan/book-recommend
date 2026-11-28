"""入库流程测试（需要数据库）。"""

from __future__ import annotations

import pytest

from apps.books.models import Book
from apps.crawler.models import CrawlJob, CrawlRawBook
from apps.crawler.services.importer import import_raws

pytestmark = pytest.mark.django_db


def _job() -> CrawlJob:
    return CrawlJob.objects.create(source=CrawlJob.SOURCE_CSV, query="sample.csv")


def _raw(job: CrawlJob, **overrides) -> CrawlRawBook:  # noqa: ANN003 - 测试辅助
    defaults = {
        "job": job,
        "source": CrawlJob.SOURCE_CSV,
        "external_id": "row-1",
        "title": "Clean Code",
        "author": "Robert C. Martin",
        "isbn": "9780132350884",
        "subjects": ["Software Engineering"],
    }
    defaults.update(overrides)
    return CrawlRawBook.objects.create(**defaults)


def test_import_creates_book_and_marks_raw() -> None:
    job = _job()
    raw = _raw(job)

    stats = import_raws(job)

    assert stats.imported == 1
    raw.refresh_from_db()
    assert raw.status == CrawlRawBook.STATUS_IMPORTED
    assert raw.book is not None
    assert raw.book.isbn == "9780132350884"
    assert raw.book.category is not None and raw.book.category.name == "计算机"
    assert raw.fingerprint


def test_duplicate_isbn_is_skipped() -> None:
    """ISBN 相同但书名不同，视为已存在（同一本书的不同著录）。"""
    existing = Book.objects.create(title="Clean Code (英文版)", author="Robert C. Martin", isbn="9780132350884")
    job = _job()
    raw = _raw(job, title="Clean Code: A Handbook")

    stats = import_raws(job)

    assert stats.duplicate == 1
    raw.refresh_from_db()
    assert raw.status == CrawlRawBook.STATUS_DUPLICATE
    assert raw.book_id == existing.id
    assert Book.objects.count() == 1


def test_duplicate_by_title_author_without_isbn() -> None:
    existing = Book.objects.create(title="深入理解计算机系统", author="Randal E. Bryant")
    job = _job()
    raw = _raw(job, title="深入理解计算机系统", author="Randal E. Bryant", isbn="", external_id="row-2")

    stats = import_raws(job)

    assert stats.duplicate == 1
    raw.refresh_from_db()
    assert raw.book_id == existing.id


def test_dry_run_does_not_touch_database() -> None:
    job = _job()
    raw = _raw(job)

    stats = import_raws(job, dry_run=True)

    assert stats.imported == 1
    raw.refresh_from_db()
    assert raw.status == CrawlRawBook.STATUS_PENDING
    assert Book.objects.count() == 0


def test_anonymous_author_does_not_trigger_title_dedupe() -> None:
    """作者缺失时会回落成「佚名」，它只是占位符，不能据此判定同名书重复。"""
    job = _job()
    _raw(job, title="Machine Learning", author="", isbn="", external_id="row-a")
    _raw(job, title="Machine Learning", author="", isbn="", external_id="row-b")

    stats = import_raws(job)

    assert stats.imported == 2
    assert stats.duplicate == 0
    assert Book.objects.count() == 2


def test_invalid_raw_without_title() -> None:
    job = _job()
    raw = _raw(job, title="", author="", external_id="row-3")

    stats = import_raws(job)

    assert stats.invalid == 1
    raw.refresh_from_db()
    assert raw.status == CrawlRawBook.STATUS_INVALID
    assert "title_missing" in raw.notes
