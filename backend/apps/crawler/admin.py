"""采集任务与原始条目的后台管理。"""

from __future__ import annotations

from django.contrib import admin

from .models import CrawlJob, CrawlRawBook


@admin.register(CrawlJob)
class CrawlJobAdmin(admin.ModelAdmin):
    """采集任务：只读统计，避免误改计数。"""

    list_display = (
        "id",
        "source",
        "query",
        "status",
        "fetched_count",
        "saved_count",
        "imported_count",
        "duplicate_count",
        "invalid_count",
        "started_at",
        "finished_at",
    )
    list_filter = ("source", "status")
    search_fields = ("query", "message")
    date_hierarchy = "started_at"
    readonly_fields = (
        "fetched_count",
        "saved_count",
        "imported_count",
        "duplicate_count",
        "invalid_count",
        "started_at",
        "finished_at",
    )


@admin.register(CrawlRawBook)
class CrawlRawBookAdmin(admin.ModelAdmin):
    """原始条目：可查看原始 JSON、清洗备注与最终对应图书。"""

    list_display = ("id", "job", "source", "title", "author", "isbn", "status", "book", "fetched_at")
    list_filter = ("status", "source")
    search_fields = ("title", "author", "isbn", "external_id")
    autocomplete_fields = ()
    readonly_fields = (
        "job",
        "source",
        "external_id",
        "payload",
        "fingerprint",
        "notes",
        "book",
        "fetched_at",
        "imported_at",
    )
