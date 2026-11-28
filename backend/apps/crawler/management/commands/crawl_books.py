"""``manage.py crawl_books``：从公开 API / CSV 抓取图书原始数据。

示例：

    # 从 Crossref 抓 3 页、每页 50 条，并立即清洗入库
    python manage.py crawl_books --source crossref --query "computer science" --rows 50 --pages 3 --clean

    # 纯离线：导入自带示例 CSV
    python manage.py crawl_books --source csv --file scripts/sample_books.csv --clean
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.crawler.models import CrawlJob, CrawlRawBook
from apps.crawler.services import SOURCE_REGISTRY, CrawlerError, get_source
from apps.crawler.services.importer import finish_job, import_raws


class Command(BaseCommand):
    help = "抓取图书原始数据并写入 crawler_raw_book（可加 --clean 立即清洗入库）"

    def add_arguments(self, parser) -> None:  # noqa: ANN001 - Django 内部类型
        parser.add_argument("--source", default="crossref", choices=list(SOURCE_REGISTRY), help="数据源")
        parser.add_argument("--query", default="computer science", help="查询词（API 源）")
        parser.add_argument("--file", default="", help="CSV 文件路径（--source csv 时使用）")
        parser.add_argument("--rows", type=int, default=50, help="每页条数")
        parser.add_argument("--pages", type=int, default=1, help="抓取页数")
        parser.add_argument("--clean", action="store_true", help="抓完立即清洗入库")
        parser.add_argument("--dry-run", action="store_true", help="配合 --clean：只统计不写库")

    def handle(self, *args: Any, **options: Any) -> None:  # noqa: ANN401
        source_name: str = options["source"]
        query: str = options["file"] or options["query"]
        rows: int = max(1, options["rows"])
        pages: int = max(1, options["pages"])

        job = CrawlJob.objects.create(
            source=source_name,
            query=query[:200],
            params={"rows": rows, "pages": pages, "clean": bool(options["clean"])},
        )
        self.stdout.write(self.style.MIGRATE_HEADING(f"[任务 #{job.pk}] {source_name} · {query}"))

        fetched = 0
        saved = 0
        try:
            source = get_source(source_name)
            for page in range(pages):
                offset = page * rows
                items = list(source.fetch(query=query, limit=rows, offset=offset))
                if not items:
                    self.stdout.write(f"  第 {page + 1} 页无数据，提前结束")
                    break

                fetched += len(items)
                for item in items:
                    # 同任务内按 external_id 去重，避免翻页重叠写重复行
                    if item.external_id and job.raws.filter(external_id=item.external_id).exists():
                        continue
                    CrawlRawBook.objects.create(
                        job=job,
                        source=source_name,
                        external_id=item.external_id[:200],
                        payload=item.payload,
                        title=(item.title or "")[:300],
                        author=(item.author or "")[:300],
                        isbn=(item.isbn or "")[:20],
                        cover_url=(item.cover_url or "")[:500],
                        description=item.description or "",
                        subjects=item.subjects or [],
                        external_rating=item.rating,
                        external_rating_count=item.rating_count,
                    )
                    saved += 1

                self.stdout.write(f"  第 {page + 1}/{pages} 页：抓取 {len(items)} 条，累计入库 {saved} 条")
                if len(items) < rows:
                    break

            job.fetched_count = fetched
            job.saved_count = saved
            job.save(update_fields=["fetched_count", "saved_count"])
            finish_job(job, status=CrawlJob.STATUS_SUCCESS)
        except (CrawlerError, FileNotFoundError) as exc:
            finish_job(job, status=CrawlJob.STATUS_FAILED, message=str(exc))
            raise CommandError(f"采集失败：{exc}") from exc
        except Exception as exc:  # noqa: BLE001 - 任何异常都要落库成 failed，方便排查
            finish_job(job, status=CrawlJob.STATUS_FAILED, message=f"{type(exc).__name__}: {exc}")
            raise

        self.stdout.write(
            self.style.SUCCESS(f"[任务 #{job.pk}] 抓取 {fetched} 条，写入原始表 {saved} 条")
        )

        if not options["clean"]:
            self.stdout.write("下一步：python manage.py clean_books --job %s" % job.pk)
            return

        stats = import_raws(job, dry_run=bool(options["dry_run"]))
        mode = "（试跑，未写库）" if options["dry_run"] else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"清洗入库{mode}：新增 {stats.imported} / 重复 {stats.duplicate} / "
                f"无效 {stats.invalid} / 失败 {stats.failed}"
            )
        )
        if stats.imported:
            self.stdout.write("提示：新书的评分汇总初始为 0，热门榜要等用户真实打分后才会变化。")
