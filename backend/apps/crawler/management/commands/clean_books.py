"""``manage.py clean_books``：把原始表里待清洗的条目入库（或将任务重跑一次）。

示例：

    python manage.py clean_books --job 3 --dry-run     # 试跑，只看统计
    python manage.py clean_books --job 3               # 实际写库
    python manage.py clean_books --all --limit 50      # 处理所有任务的待清洗条目
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.crawler.models import CrawlJob, CrawlRawBook
from apps.crawler.services.importer import import_raws


class Command(BaseCommand):
    help = "清洗 crawler_raw_book 中的待处理条目并写入 books.Book"

    def add_arguments(self, parser) -> None:  # noqa: ANN001 - Django 内部类型
        parser.add_argument("--job", type=int, default=None, help="指定任务 ID")
        parser.add_argument("--all", action="store_true", help="处理所有仍有待清洗条目的任务")
        parser.add_argument("--limit", type=int, default=None, help="每个任务最多处理多少条")
        parser.add_argument("--dry-run", action="store_true", help="只统计，不写库")

    def handle(self, *args: Any, **options: Any) -> None:  # noqa: ANN401
        job_id: int | None = options["job"]
        process_all: bool = options["all"]
        dry_run: bool = options["dry_run"]
        limit: int | None = options["limit"]

        if job_id is None and not process_all:
            raise CommandError("请指定 --job <id> 或 --all")

        if job_id is not None:
            jobs = list(CrawlJob.objects.filter(pk=job_id))
            if not jobs:
                raise CommandError(f"任务 #{job_id} 不存在")
        else:
            pending_ids = (
                CrawlRawBook.objects.filter(status=CrawlRawBook.STATUS_PENDING)
                .values_list("job_id", flat=True)
                .distinct()
            )
            jobs = list(CrawlJob.objects.filter(pk__in=list(pending_ids)))

        if not jobs:
            self.stdout.write("没有待清洗的条目。")
            return

        total_imported = total_duplicate = total_invalid = total_failed = 0
        for job in jobs:
            pending = job.raws.filter(status=CrawlRawBook.STATUS_PENDING).count()
            self.stdout.write(self.style.MIGRATE_HEADING(f"[任务 #{job.pk}] 待清洗 {pending} 条"))
            stats = import_raws(job, dry_run=dry_run, limit=limit)
            total_imported += stats.imported
            total_duplicate += stats.duplicate
            total_invalid += stats.invalid
            total_failed += stats.failed
            self.stdout.write(
                f"  新增 {stats.imported} / 重复 {stats.duplicate} / "
                f"无效 {stats.invalid} / 失败 {stats.failed}"
            )

        mode = "（试跑，未写库）" if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"合计{mode}：新增 {total_imported} / 重复 {total_duplicate} / "
                f"无效 {total_invalid} / 失败 {total_failed}"
            )
        )
