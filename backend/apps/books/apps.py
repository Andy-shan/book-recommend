"""图书域 AppConfig：注册信号。"""

from __future__ import annotations

from django.apps import AppConfig


class BooksConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.books"
    verbose_name = "图书"

    def ready(self) -> None:
        """导入信号模块，完成缓存失效逻辑的注册。"""
        from apps.books import signals  # noqa: F401  仅注册副作用
