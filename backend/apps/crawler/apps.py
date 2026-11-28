"""采集应用配置。"""

from __future__ import annotations

from django.apps import AppConfig


class CrawlerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.crawler"
    verbose_name = "数据采集与清洗"
