"""数据采集域模型。

两层存储：

1. ``CrawlJob``    —— 一次采集任务（来源、查询词、统计、状态），便于审计与复跑；
2. ``CrawlRawBook`` —— 原始条目（保留抓到的原始 JSON + 归一化后的关键字段），
   清洗结果与入库去向都记在这里，做到「原始数据可追溯、清洗过程可回放」。

采集与清洗严格分离：抓取只写 Raw，清洗通过 ``manage.py clean_books`` 才写 ``books.Book``。
"""

from __future__ import annotations

from django.conf import settings
from django.db import models


class CrawlJob(models.Model):
    """一次采集任务。"""

    SOURCE_CROSSREF = "crossref"
    SOURCE_OPENALEX = "openalex"
    SOURCE_CSV = "csv"
    SOURCE_CHOICES = [
        (SOURCE_CROSSREF, "Crossref（公开 API）"),
        (SOURCE_OPENALEX, "OpenAlex（公开 API）"),
        (SOURCE_CSV, "CSV 导入"),
    ]

    STATUS_RUNNING = "running"
    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_RUNNING, "运行中"),
        (STATUS_SUCCESS, "成功"),
        (STATUS_FAILED, "失败"),
    ]

    source = models.CharField("数据来源", max_length=20, choices=SOURCE_CHOICES)
    query = models.CharField("查询词 / 文件名", max_length=200, blank=True, default="")
    params = models.JSONField("采集参数", default=dict, blank=True)

    status = models.CharField("状态", max_length=16, choices=STATUS_CHOICES, default=STATUS_RUNNING)
    fetched_count = models.PositiveIntegerField("抓取条数", default=0)
    saved_count = models.PositiveIntegerField("写入原始表条数", default=0)
    imported_count = models.PositiveIntegerField("清洗入库条数", default=0)
    duplicate_count = models.PositiveIntegerField("重复条数", default=0)
    invalid_count = models.PositiveIntegerField("无效条数", default=0)
    message = models.TextField("备注 / 错误信息", blank=True, default="")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="发起人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crawl_jobs",
    )
    started_at = models.DateTimeField("开始时间", auto_now_add=True)
    finished_at = models.DateTimeField("结束时间", null=True, blank=True)

    class Meta:
        db_table = "crawler_job"
        verbose_name = "采集任务"
        verbose_name_plural = "采集任务"
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"#{self.pk} {self.source} {self.query}".strip()


class CrawlRawBook(models.Model):
    """原始图书条目（未清洗 / 清洗后 / 已入库）。"""

    STATUS_PENDING = "pending"
    STATUS_IMPORTED = "imported"
    STATUS_DUPLICATE = "duplicate"
    STATUS_INVALID = "invalid"
    STATUS_CHOICES = [
        (STATUS_PENDING, "待清洗"),
        (STATUS_IMPORTED, "已入库"),
        (STATUS_DUPLICATE, "重复（已存在）"),
        (STATUS_INVALID, "无效（缺关键字段）"),
    ]

    job = models.ForeignKey(
        CrawlJob,
        verbose_name="所属任务",
        on_delete=models.CASCADE,
        related_name="raws",
    )
    source = models.CharField("数据来源", max_length=20, blank=True, default="")
    external_id = models.CharField("外部 ID（DOI / OpenAlex ID / 行号）", max_length=200, blank=True, default="")

    # 抓到的原始 JSON，保留完整现场
    payload = models.JSONField("原始 JSON", default=dict, blank=True)

    # 归一化后的关键字段（清洗前后都可能读它）
    title = models.CharField("书名", max_length=300, blank=True, default="")
    author = models.CharField("作者", max_length=300, blank=True, default="")
    isbn = models.CharField("ISBN", max_length=20, blank=True, default="")
    cover_url = models.CharField("封面地址", max_length=500, blank=True, default="")
    description = models.TextField("简介", blank=True, default="")
    subjects = models.JSONField("主题词 / 标签原始值", default=list, blank=True)
    external_rating = models.FloatField("外部评分（原始刻度）", null=True, blank=True)
    external_rating_count = models.IntegerField("外部评分人数", null=True, blank=True)

    fingerprint = models.CharField("指纹（书名+作者）", max_length=40, blank=True, default="", db_index=True)
    status = models.CharField("清洗状态", max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING)
    notes = models.JSONField("清洗备注", default=list, blank=True)

    book = models.ForeignKey(
        "books.Book",
        verbose_name="对应图书",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crawl_raws",
    )
    fetched_at = models.DateTimeField("抓取时间", auto_now_add=True)
    imported_at = models.DateTimeField("入库时间", null=True, blank=True)

    class Meta:
        db_table = "crawler_raw_book"
        verbose_name = "原始图书条目"
        verbose_name_plural = "原始图书条目"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["status"], name="idx_raw_status"),
            models.Index(fields=["source", "external_id"], name="idx_raw_source_ext"),
        ]

    def __str__(self) -> str:
        return f"[{self.status}] {self.title or '(无书名)'}"
